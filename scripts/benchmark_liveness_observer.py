#!/usr/bin/env python3
"""Read-only operational progress observer; never qualifies data or controls workers."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

TAIL_BYTES = 1024 * 1024
PX_STALE = 60 * 60
PUBLICATION_STALE = 45 * 60
METRICS_STALE = 15 * 60


def backlog_attention_needed(metrics, errors=()):
    """Pure backlog visibility: queued/cached backlog or collection failure.

    Additive observability only; never changes stall warnings, recovery,
    qualification, or free-space behavior. Mirrors Rust
    `attention_needed(queued, cached, has_error)`.
    Fail-visible: unavailable metrics, unexpected input shapes, or any
    collection error request attention rather than reporting clear.
    """
    if not isinstance(metrics, dict):
        return True
    queued = metrics.get("queued", 0)
    cached = metrics.get("cached_awaiting_publication", 0)
    if type(queued) is not int or type(cached) is not int:
        return True
    return bool(queued > 0 or cached > 0 or errors)


def tail(path):
    with path.open("rb") as stream:
        stream.seek(0, 2)
        stream.seek(max(0, stream.tell() - TAIL_BYTES))
        return stream.read().decode("utf-8", errors="replace").splitlines()


def latest(lines, prefix):
    return next((line[len(prefix):].strip() for line in reversed(lines)
                 if line.startswith(prefix)), None)


def publication_observation(lines):
    """Pair markers in order; never attach old counts to a newer snapshot."""
    pending = None
    complete = None
    raw_report = None
    attach_report = False
    for line in lines:
        if line.startswith("VERIFIED_BENCHMARK_DATA_BRANCH "):
            pending = line.split(" ", 1)[1].strip()
            attach_report = False
        elif line.startswith("NEUTRAL_DATA_BRANCH_VERIFIED "):
            if pending and re.fullmatch(r"[0-9a-f]{40}", pending):
                complete = {
                    "reported_verified_sha": pending,
                    "reported_verified_utc": line.split(" ", 1)[1].strip(),
                }
                raw_report = None
                attach_report = True
            else:
                attach_report = False
            pending = None
        elif line.startswith("READ_METRICS_PUBLICATION_PROGRESS ") and attach_report:
            raw_report = line.split(" ", 1)[1]
    if not complete or not complete["reported_verified_utc"]:
        raise ValueError("publication marker unavailable")
    if raw_report is not None:
        report = json.loads(raw_report)
        counts = {}
        for kind in ("archive", "px"):
            row = report[kind]
            names = ("successful", "covered_measured", "uncovered_measured", "unbound")
            if any(type(row.get(name)) is not int or row[name] < 0 for name in names):
                raise ValueError("invalid published metric counts")
            if any(row[name] > row["successful"] for name in names[1:]):
                raise ValueError("published metric counts exceed successful arms")
            counts[kind] = {name: row[name] for name in names}
        if any("defined_values" in report[k] for k in ("archive", "px")):
            from benchmarks.assembler_bench.metric_catalog_read import catalog
            for kind, row in counts.items():
                values = report[kind]["defined_values"]
                if set(values) != set(catalog()) or any(
                        type(v) is not int or not 0 <= v <= row[key.split("_",1)[0]+"_measured"]
                        for key, v in values.items()):
                    raise ValueError("invalid published defined-value counts")
                row["defined_values"] = values
        complete["reported_metric_coverage"] = counts
    return complete


def collect(index, publisher, worker, previous, now, *, boundary_root=None, boundary_probe=None):
    observations = {}
    errors = []
    try:
        raw = index.read_bytes()
        entries = json.loads(raw)["entries"]
        if not isinstance(entries, dict):
            raise ValueError("invalid receipt index entries")
        digest = hashlib.sha256(raw).hexdigest()
        prior = previous.get("px", {})
        observations["px"] = {
            "observed_index_entries": len(entries), "index_sha256": digest,
            "last_change_epoch": prior.get("last_change_epoch", now)
            if prior.get("index_sha256") == digest else now,
        }
    except (OSError, ValueError, KeyError) as exc:
        errors.append(f"receipt_index: {type(exc).__name__}")
    try:
        current = publication_observation(tail(publisher))
        prior = previous.get("publication", {})
        current["last_change_epoch"] = (
            prior.get("last_change_epoch", now)
            if prior.get("reported_verified_sha") == current["reported_verified_sha"] else now
        )
        coverage = current.get("reported_metric_coverage")
        if coverage is not None:
            measured = tuple(coverage[k][stage] for k in ("archive", "px")
                             for stage in ("covered_measured", "uncovered_measured"))
            prior_coverage = prior.get("reported_metric_coverage", {})
            old_measured = tuple(prior_coverage.get(k, {}).get(stage)
                                 for k in ("archive", "px")
                                 for stage in ("covered_measured", "uncovered_measured"))
            # Compare individual value counts too when the publisher reports
            # them; a proof stage alone does not imply all five values exist.
            value_counts = tuple(coverage[k].get("defined_values") for k in ("archive", "px"))
            old_value_counts = tuple(prior_coverage.get(k, {}).get("defined_values")
                                     for k in ("archive", "px"))
            current["metric_coverage_last_change_epoch"] = (
                prior.get("metric_coverage_last_change_epoch", now)
                if measured == old_measured and value_counts == old_value_counts else now
            )
        observations["publication"] = current
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        errors.append(f"publisher_log: {type(exc).__name__}")
    try:
        report = latest(tail(worker), "READ_METRICS_QUEUE_PROGRESS ")
        if report is None:
            raise ValueError("worker progress marker unavailable")
        counts = json.loads(report)
        names = ("queued", "pending_compute", "cached_awaiting_publication")
        if any(type(counts.get(name)) is not int or counts[name] < 0 for name in names):
            raise ValueError("invalid queue counts")
        if counts["pending_compute"] + counts["cached_awaiting_publication"] != counts["queued"]:
            raise ValueError("inconsistent queue counts")
        if "queue_state_sha256" in counts:
            digest = counts["queue_state_sha256"]
            if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
                raise ValueError("invalid queue state digest")
            names += ("queue_state_sha256",)
        prior = previous.get("metrics", {})
        key = tuple(counts[name] for name in names)
        unchanged = all(prior.get(name) == value for name, value in zip(names, key))
        observations["metrics"] = {
            **{name: counts[name] for name in names},
            "last_change_epoch": prior.get("last_change_epoch", now) if unchanged else now,
        }
    except (OSError, ValueError, TypeError) as exc:
        errors.append(f"worker_log: {type(exc).__name__}")
    warnings = []
    for kind, limit in (("px", PX_STALE), ("publication", PUBLICATION_STALE),
                        ("metrics", METRICS_STALE)):
        observation = observations.get(kind)
        if not observation:
            continue
        age = max(0, now - observation["last_change_epoch"])
        observation["unchanged_seconds"] = age
        if kind == "metrics" and observation["pending_compute"] == 0:
            continue
        if age >= limit:
            warnings.append(kind + "_no_observed_progress")
    publication = observations.get("publication", {})
    metrics = observations.get("metrics", {})
    if "metric_coverage_last_change_epoch" in publication:
        age = max(0, now - publication["metric_coverage_last_change_epoch"])
        publication["metric_coverage_unchanged_seconds"] = age
        if metrics.get("cached_awaiting_publication", 0) and age >= PUBLICATION_STALE:
            warnings.append("metric_coverage_no_observed_progress")
    if boundary_root is not None:
        from benchmarks.assembler_bench.build_drain_claim import observe
        boundary = (boundary_probe or observe)(boundary_root, now)
        observations["maintenance"] = boundary
        if boundary["status"] == "unverified_claim":
            warnings.append("maintenance_claim_unverified")
        elif boundary["status"] == "expired_claim":
            warnings.append("maintenance_claim_expired")
        if boundary.get("controller_state") not in (None, "live"):
            warnings.append("maintenance_claim_owner_unavailable")
    backlog = backlog_attention_needed(observations.get("metrics"), errors)
    return {"observed_epoch": now, **observations, "warnings": warnings, "errors": errors,
            "qualification_claim": False, "backlog_attention_needed": backlog}


def read_previous(path):
    try:
        value = json.loads(path.read_text())
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def write_status(path, data):
    temporary = path.with_name(path.name + ".new")
    try:
        temporary.write_text(json.dumps(data, sort_keys=True, indent=2) + "\n")
        os.replace(temporary, path)
    except OSError:
        try:
            temporary.unlink()
        except OSError:
            pass
        raise


def record_status(path, report):
    """Persist a report; a write failure must not end unattended observation.

    The caller keeps the report in memory as the next prior, so progress ages
    stay honest across a full or unwritable filesystem until a write succeeds.
    """
    try:
        write_status(path, report)
        return True
    except OSError as exc:
        print(json.dumps({"status_write_error": type(exc).__name__,
                          "observed_epoch": report.get("observed_epoch")},
                         sort_keys=True), flush=True)
        return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("index", "publisher", "worker", "status"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--boundary-root", type=Path, default=None)
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    prior = read_previous(args.status)
    while True:
        report = collect(args.index, args.publisher, args.worker, prior, int(time.time()),
                         boundary_root=args.boundary_root)
        wrote = record_status(args.status, report)
        if wrote and (args.once or prior.get("warnings") != report["warnings"]
                      or prior.get("errors") != report["errors"]):
            print(json.dumps(report, sort_keys=True), flush=True)
        if args.once:
            if not wrote:
                raise SystemExit(1)
            return
        prior = report
        time.sleep(60)


if __name__ == "__main__":
    main()
