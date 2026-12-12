"""Fail-closed finalization of one completed PX explorer cohort.

A tool that has reached 662 verified terminal arms becomes two
publisher-shaped per-cohort per-sample files, one
``ivanka.exploratory.benchmark.receipt.v1`` and a staged registry row. This
module never mutates the active registry: ``px_registry_migration`` owns that
STOP-bound transaction, and the live supervisor owns execution.

Every input is re-derived from the receipt index and the immutable per-arm
receipts. A missing, pending, blocked, retried or unverifiable arm refuses the
whole tool; no partial cohort is ever published.
"""
import argparse
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import re
import tempfile

from . import exploratory_policy, exploratory_publication
from . import px_cohort_scheduler as sched

RECEIPT_SCHEMA = "ivanka.exploratory.benchmark.receipt.v1"
SUMMARY_SCHEMA = "ivanka.px.finalization.v1"
WINDOW = re.compile(r"[0-9]{8}T[0-9]{6}Z\Z")


class FinalizationError(ValueError):
    """A tool is not honestly complete, or an input does not verify."""


def _digest(path):
    return sched.sha256_file(path)


def _load(path):
    try:
        return json.loads(Path(path).read_bytes())
    except (OSError, ValueError) as exc:
        raise FinalizationError("cannot read JSON: " + str(path)) from exc


def _atomic_json(path, data):
    """Publish one complete document; never leave a torn half file."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = (json.dumps(data, sort_keys=True, separators=(",", ":"))
               + "\n").encode()
    fd, name = tempfile.mkstemp(prefix=target.name + ".", dir=target.parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(name, target)
    except BaseException:
        try:
            os.unlink(name)
        except OSError:
            pass
        raise
    return target


def _item(data, tool_id):
    item = next((x for x in data["candidates"] if x["id"] == tool_id), None)
    if item is None:
        raise FinalizationError("unknown explorer: " + str(tool_id))
    return item


def _expected_identities(plan, tool_id):
    arms = [arm for arm in plan["arm_identities"] if arm["tool_id"] == tool_id]
    expected = sched.PHYSICAL_COUNT + sched.SYNTHETIC_COUNT
    if len(arms) != expected:
        raise FinalizationError(
            f"explorer {tool_id} has {len(arms)} planned arms, expected {expected}")
    if len({sched.receipt_id(arm) for arm in arms}) != expected:
        raise FinalizationError("duplicate planned arm identity: " + tool_id)
    return arms


def _blocked_ids(plan):
    return {entry["arm"]["tool_id"] + "-" + entry["arm"]["cohort"] + "-"
            + entry["arm"]["alias"] for entry in plan.get("blocked", [])}


def _success_row(root, arm, receipt):
    """Bind the retained per-arm measurement to its immutable receipt."""
    path = Path(root) / "results" / (sched.receipt_id(arm) + "-results.json")
    if not path.is_file():
        raise FinalizationError("successful arm has no retained result: "
                                + sched.receipt_id(arm))
    data = _load(path)
    if (data.get("schema") != sched.RESULT_SCHEMA
            or data.get("tool_id") != arm["tool_id"]
            or data.get("cohort") != arm["cohort"]
            or data.get("source_commit") != arm["source_commit"]
            or data.get("adapter_commit") != arm["adapter_commit"]
            or data.get("image_sha256") != arm["image_sha256"]):
        raise FinalizationError("result does not match its arm: "
                                + sched.receipt_id(arm))
    samples = data.get("samples")
    if not isinstance(samples, list) or len(samples) != 1:
        raise FinalizationError("result carries no single sample: "
                                + sched.receipt_id(arm))
    row = samples[0]
    if row.get("alias") != arm["alias"] or row.get("outcome") != "success":
        raise FinalizationError("result alias/outcome differs: "
                                + sched.receipt_id(arm))
    score = row.get("score")
    if type(score) not in (int, float) or not math.isfinite(score) or score < 0:
        raise FinalizationError("success has no genuine score: "
                                + sched.receipt_id(arm))
    seconds = row.get("seconds")
    fallback = False
    if (type(seconds) not in (int, float) or not math.isfinite(seconds)
            or seconds <= 0):
        # Historical rows omitted the runtime; the indexed receipt attests it.
        # Prefer the comparable in-container proof when the receipt carries
        # one, otherwise keep the legacy launcher seconds unchanged.
        from . import px_timing_semantics as timing
        seconds = (timing.comparable_seconds(receipt)
                   if timing.attested(receipt) else receipt.get("seconds"))
        fallback = True
    if (type(seconds) not in (int, float) or not math.isfinite(seconds)
            or seconds <= 0):
        raise FinalizationError("success has no attested seconds: "
                                + sched.receipt_id(arm))
    return {"alias": arm["alias"], "outcome": "success", "score": score,
            "seconds": seconds}, fallback


def _failure_row(arm, receipt):
    reason = receipt.get("failure_reason")
    if reason not in sched.FAILURE_REASONS:
        raise FinalizationError("failure has no classified reason: "
                                + sched.receipt_id(arm))
    return {"alias": arm["alias"], "outcome": "failure",
            "failure_reason": reason}


def collect(root, plan, tool_id):
    """Return publisher-shaped rows for one fully final tool, else refuse."""
    arms = _expected_identities(plan, tool_id)
    ids = {sched.receipt_id(arm) for arm in arms}
    accepted = set(plan.get("accepted_ids", []))
    pending = {sched.receipt_id(arm) for arm in plan.get("pending", [])} & ids
    blocked = _blocked_ids(plan) & ids
    missing = sorted(ids - accepted)
    if missing or pending or blocked:
        raise FinalizationError(
            f"explorer {tool_id} is not final: accepted {len(ids & accepted)}"
            f"/{len(ids)}, pending {len(pending)}, blocked {len(blocked)}")
    rows = {cohort: [] for cohort in sched.COHORTS}
    fallbacks = []
    for arm in arms:
        receipt = sched.verify_receipt(root, arm)
        if receipt is None:
            raise FinalizationError("accepted arm lost its receipt: "
                                    + sched.receipt_id(arm))
        if receipt["outcome"] == "success":
            row, fallback = _success_row(root, arm, receipt)
            if fallback:
                fallbacks.append(sched.receipt_id(arm))
        elif receipt["outcome"] == "failure":
            row = _failure_row(arm, receipt)
        else:
            raise FinalizationError("unknown terminal outcome: "
                                    + sched.receipt_id(arm))
        rows[arm["cohort"]].append(row)
    for cohort, expected in sched.EXPECTED_COUNTS.items():
        if len(rows[cohort]) != expected:
            raise FinalizationError(
                f"{tool_id} {cohort} has {len(rows[cohort])} rows, expected {expected}")
        try:
            exploratory_publication._validate_samples(
                rows[cohort], expected, cohort)
        except ValueError as exc:
            raise FinalizationError(
                f"{tool_id} {cohort} rows do not publish: {exc}") from exc
    return rows, {"receipt_seconds_fallback_arms": len(fallbacks)}


def _window_id(now):
    value = now or datetime.now(timezone.utc)
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    text = str(value)
    if not WINDOW.fullmatch(text):
        raise FinalizationError("window id must be YYYYmmddTHHMMSSZ")
    return text


def _inside(root, path):
    resolved_root = Path(root).resolve()
    resolved = Path(path).resolve()
    if not resolved.is_relative_to(resolved_root):
        raise FinalizationError("finalization output escapes the runtime root")
    return resolved


def finalize_tool(root, registry_path, tool_id, *, source=None,
                  provenance_root=None, output_dir=None, now=None):
    """Write aggregates, benchmark receipt and a staged registry row.

    The active registry is never modified. A tool that is not honestly final
    raises :class:`FinalizationError` before any file is written.
    """
    registry_path = Path(registry_path)
    root = Path(root).resolve()
    data = exploratory_policy.checked(
        registry_path, provenance_root=provenance_root)
    item = _item(data, tool_id)
    if item["status"] != "pilot":
        raise FinalizationError(
            "only a pilot can be finalized, current status: " + item["status"])
    if source is None:
        from . import px_execution
        source = px_execution.load_cohort()
    plan = sched.build_plan(
        registry_path, source, root, provenance_root=provenance_root)
    rows, counters = collect(root, plan, tool_id)
    window = _window_id(now)
    out = _inside(root, output_dir if output_dir is not None else
                  Path(root) / "receipts" / "finalization" / f"{tool_id}-{window}")
    receipt_path = Path(root) / "receipts" / f"benchmark-{tool_id}-{window}.json"
    if receipt_path.exists():
        raise FinalizationError("benchmark receipt already exists: "
                                + str(receipt_path))
    if out.exists() and any(out.iterdir()):
        raise FinalizationError("finalization window is already used: "
                                + str(out))
    out.mkdir(parents=True, exist_ok=True)
    adapter = data["adapter_branch_commits"][tool_id]
    cohorts = {}
    digests = {}
    for cohort in sched.COHORTS:
        target = out / f"results-{tool_id}-{cohort}.json"
        document = {
            "schema": sched.RESULT_SCHEMA, "status": "benchmarked",
            "tool_id": tool_id, "source_commit": item["source_commit"],
            "adapter_commit": adapter, "image_sha256": item["image_sha256"],
            "cohort": cohort,
            "expected_sample_count": sched.EXPECTED_COUNTS[cohort],
            "samples": rows[cohort],
        }
        _atomic_json(target, document)
        digests[cohort] = _digest(target)
        cohorts[cohort] = {
            "expected_sample_count": sched.EXPECTED_COUNTS[cohort],
            "results_path": str(target),
            "results_sha256": digests[cohort],
            "samples": len(rows[cohort]),
            "successes": sum(row["outcome"] == "success"
                             for row in rows[cohort]),
            "failures": sum(row["outcome"] == "failure"
                            for row in rows[cohort]),
        }
    receipt = {
        "schema": RECEIPT_SCHEMA, "tool_id": tool_id,
        "source_commit": item["source_commit"], "adapter_commit": adapter,
        "image_sha256": item["image_sha256"], "qualifying": False,
        "completed_nonqualifying_cohort": True, "window_id": window,
        "registry_sha256": _digest(registry_path),
        "plan_sha256": sched._plan_digest(plan),
        "receipt_index_sha256": _digest(sched.index_path(root)),
        "cohorts": cohorts, "per_sample_results_sha256": digests,
        "receipt_seconds_fallback_arms": counters[
            "receipt_seconds_fallback_arms"],
    }
    receipt_path = _atomic_json(receipt_path, receipt)
    staged = json.loads(registry_path.read_bytes())
    staged_item = next(x for x in staged["candidates"] if x["id"] == tool_id)
    staged_item["status"] = "benchmarked"
    staged_item["benchmark_evidence"] = {
        "path": str(receipt_path), "sha256": _digest(receipt_path)}
    staged_path = _atomic_json(out / "staged-registry.json", staged)
    try:
        exploratory_policy.checked(
            staged_path, provenance_root=provenance_root)
    except ValueError as exc:
        raise FinalizationError(
            "staged registry does not verify: " + str(exc)) from exc
    summary = {
        "schema": SUMMARY_SCHEMA, "tool_id": tool_id, "window_id": window,
        "benchmark_receipt": str(receipt_path),
        "benchmark_receipt_sha256": _digest(receipt_path),
        "staged_registry": str(staged_path),
        "staged_registry_sha256": _digest(staged_path),
        "cohorts": cohorts,
        "receipt_seconds_fallback_arms": counters[
            "receipt_seconds_fallback_arms"],
        "next": ("STOP-bound px_registry_migration with the staged registry; "
                 "this tool never takes the exclusive worker"),
    }
    _atomic_json(out / "finalization.json", summary)
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True)
    parser.add_argument("--registry", required=True)
    parser.add_argument("--tool", required=True)
    parser.add_argument("--output-dir")
    parser.add_argument("--window")
    args = parser.parse_args(argv)
    summary = finalize_tool(
        args.root, args.registry, args.tool,
        output_dir=args.output_dir, now=args.window)
    print(json.dumps(summary, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
