"""Join exact guarded physical batches to the immutable rival matrix."""
import argparse
import json
import re
from pathlib import Path

from benchmarks.fail_closed_guard.binding import CID
from benchmarks.fail_closed_guard.teardown import valid_proof

from .gate import BASELINES, SCORE_ORIGIN, summarize_gate
from .gate_metrics import RAM_ORIGIN, weighted_bounds, successful
from .p1_full464_controller import input_fingerprint, sha256
from .p1_physical_score import score_final_max

ROSTER = {f"R{i:03d}" for i in range(1, 199)}


def read_json(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"missing regular file: {path.name}")
    return json.loads(path.read_text())


def read_rows(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"missing regular file: {path.name}")
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def verify_arm(folder, row, image, commit, *, scorer=score_final_max):
    """Verify same-image provenance and independently recompute successful MAX."""
    arm = row["result"]
    if (read_json(folder / "case.json") != row
            or row["candidate_image"] != image
            or row["candidate_source_commit"] != commit
            or row["input_sha256"] != input_fingerprint(row["case_hashes"])
            or arm["sha256"] != image
            or arm.get("truth_used_at_assembly_time") is not False):
        raise ValueError("case provenance differs")
    guard = row["guard"]
    proof = guard.get("teardown") or {}
    cid = proof.get("cid") or ""
    if arm.get("status") == "failed":
        if not CID.fullmatch(cid) or not valid_proof(proof, cid):
            raise ValueError("failed case lacks proof of attempted container teardown")
        return arm
    if (not successful(arm) or guard.get("status") != "completed"
            or not CID.fullmatch(cid) or not valid_proof(proof, cid)
            or arm.get("container_dead") is not True
            or arm.get("score_origin") != SCORE_ORIGIN):
        raise ValueError("successful case lacks completed guard")
    if arm.get("ram_origin") == RAM_ORIGIN and (
            type(arm.get("peak_sampled_rss_bytes")) is not int
            or arm["peak_sampled_rss_bytes"] <= 0
            or arm["peak_sampled_rss_bytes"] != guard.get("peak_rss")
            or guard.get("rss_sample_scope") != "whole_container_process_tree"):
        raise ValueError("comparable RAM provenance differs")
    score, digest = scorer(folder)
    if score != arm["score"] or digest != arm["output_sha256"]["conseq.csv"]:
        raise ValueError("independent final MAX readback differs")
    return arm


def batch_rows(root, image, commit, *, scorer=score_final_max):
    """Only a completed batch with an exact ordered receipt roster is accepted."""
    root = Path(root)
    prepared = read_json(root / "prepared_manifest.json")
    summary = read_json(root / "summary.json")
    rows = read_rows(root / "results.jsonl")
    ids = [row["case_id"] for row in rows]
    if (prepared.get("candidate_image") != image
            or prepared.get("candidate_source_commit") != commit
            or summary.get("prepared_manifest_sha256") != sha256(root / "prepared_manifest.json")
            or summary.get("spawned") is not True
            or not ids or len(ids) != len(set(ids))
            or ids != summary["cases_completed"]
            or summary["cases_selected"] != prepared["explicit_case_list"]
            or ids != prepared["explicit_case_list"][:len(ids)]):
        raise ValueError("batch identity or roster differs")
    for row in rows:
        cid = row["case_id"]
        alias = cid.removeprefix("physical-canary-")
        if cid == alias or alias not in ROSTER or (root / cid).is_symlink():
            raise ValueError("unexpected physical alias")
        yield alias, row["input_sha256"], verify_arm(
            root / cid, row, image, commit, scorer=scorer)


def campaign_batches(root, expected_sha, image, commit):
    """Snapshot completed singleton batches from one pinned guarded campaign."""
    root = Path(root)
    if root.resolve() != root or not root.is_dir():
        raise ValueError("campaign root must be canonical")
    manifest_path = root / "campaign.json"
    manifest = read_json(manifest_path)
    if (sha256(manifest_path) != expected_sha
            or manifest["schema"] != "ivanka.core.parallel-campaign.v1"
            or manifest["armed"] is not True
            or manifest["candidate_image"] != image
            or manifest["candidate_source_commit"] != commit
            or manifest.get("calibration_plan_sha256") is not None
            or manifest.get("calibration_rival") is not None
            or manifest["parallel_contract"]["priority"] != 0
            or manifest["parallel_contract"]["profile"]["background"] is not False):
        raise ValueError("campaign identity differs")
    cases = manifest["explicit_case_list"]
    if (not cases or len(set(cases)) != len(cases)
            or not set(cases) <= {"physical-canary-" + alias for alias in ROSTER}):
        raise ValueError("campaign roster differs")
    batches = []
    for case in cases:
        folder = root / case / "result"
        if (root / case).is_symlink() or folder.is_symlink():
            raise ValueError("campaign batch is symlinked")
        summary = folder / "summary.json"
        if not summary.exists() and not summary.is_symlink():
            continue
        prepared = read_json(folder / "prepared_manifest.json")
        if prepared["explicit_case_list"] != [case]:
            raise ValueError("campaign batch roster differs")
        # join() independently validates completion, image, input and guard.
        batches.append(folder)
    if sha256(manifest_path) != expected_sha:
        raise ValueError("campaign changed during readback")
    return batches


def join(baseline, expected_sha, batches, image, commit, *, scorer=score_final_max):
    """Do not inherit candidate results from a prior image, even for controls."""
    baseline = Path(baseline)
    if (not re.fullmatch(r"[0-9a-f]{64}", image)
            or not re.fullmatch(r"[0-9a-f]{40}", commit)):
        raise ValueError("candidate identity is malformed")
    if sha256(baseline) != expected_sha:
        raise ValueError("frozen matrix digest differs")
    rows = read_rows(baseline)
    original = {row["id"]: row for row in rows}
    inputs = {row["input_sha256"] for row in rows}
    if (len(rows) != 198 or set(original) != ROSTER or len(inputs) != 198
            or any(not re.fullmatch(r"[0-9a-f]{64}", value) for value in inputs)):
        raise ValueError("frozen matrix lacks exact unique physical inputs")
    if any(row.get("cohort") != "real" for row in rows):
        raise ValueError("frozen matrix lacks exact 198-case roster")
    joined = {}
    for batch in batches:
        for alias, fingerprint, arm in batch_rows(batch, image, commit, scorer=scorer):
            old = original[alias]
            if alias in joined or fingerprint != old["input_sha256"]:
                raise ValueError("duplicate candidate or differing frozen input")
            joined[alias] = {**old, "results": {
                **{k: v for k, v in old["results"].items() if k != "ivanka"},
                "ivanka": arm}}
    return [joined[alias] for alias in sorted(joined)]


def evaluate(rows, *, weight_registry=None):
    """Partial cohorts show sample failures, never a dominance pass."""
    from benchmarks.weighted_alignment import METHOD, MINIMUM, WEIGHTED, covered_arm, row_weight, summarize_candidate
    from benchmarks.uncovered_consensus import COVERED_PHYSICAL_ORIGIN
    errors, per_case = [], []
    if weight_registry is not None:
        rows = weight_registry.attach_rows(rows)
    for row in rows:
        try:
            arms = {t: covered_arm(a, "real") for t, a in row["results"].items()}
        except (ValueError, TypeError, KeyError, OverflowError):
            errors.append(row["id"] + ":invalid_covered_alignment_evidence")
            continue
        if any(successful(a) and a.get("score_origin") != COVERED_PHYSICAL_ORIGIN for a in arms.values()):
            errors.append(row["id"] + ":historical_or_mixed_alignment_revision")
            continue
        rivals = {t: arms[t] for t in BASELINES if successful(arms.get(t))}
        candidate = arms["ivanka"]
        try:
            minimum, scores = row_weight(arms, row["input_sha256"])
        except (ValueError, TypeError, ArithmeticError):
            errors.append(row["id"] + ":invalid_unmapped_weight_evidence")
            continue
        if rivals and not scores:
            errors.append(row["id"] + ":weight_denominator_unavailable")
        per_case.append({"id": row["id"], MINIMUM: minimum, WEIGHTED: scores})
        if successful(candidate):
            errors.extend(weighted_bounds(row["id"], candidate, rivals, multi=False,
                                        competitors=BASELINES))
        elif rivals:
            errors.append(row["id"] + ":candidate_not_success")
    missing = sorted(ROSTER - {row["id"] for row in rows})
    result = {"observed": len(rows), "missing": missing, "sample_errors": errors,
              "alignment_revision": METHOD, "per_case_weighted_alignment": per_case,
              "candidate_weighted_alignment": summarize_candidate(per_case),
              "p0_pass": False, "gate": None}
    if not missing and len(rows) == 198:
        result["gate"] = summarize_gate(rows, cohorts=("real",))
        result["p0_pass"] = not errors and result["gate"]["pass"]
    return result

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", required=True, type=Path)
    parser.add_argument("--baseline-sha256", required=True)
    parser.add_argument("--batch", action="append", default=[], type=Path)
    parser.add_argument("--campaign", action="append", nargs=2, default=[], metavar=("ROOT","SHA256"))
    parser.add_argument("--image", required=True)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--weight-registry", type=Path)
    parser.add_argument("--weight-registry-sha256")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    from benchmarks.weighted_alignment import WeightRegistry
    registry = WeightRegistry.optional(args.weight_registry, args.weight_registry_sha256)
    batches = list(args.batch)
    for root, pin in args.campaign:
        batches.extend(campaign_batches(Path(root), pin, args.image, args.commit))
    if not batches:
        parser.error("no completed physical batches")
    report = evaluate(join(args.baseline, args.baseline_sha256, batches,
                           args.image, args.commit), weight_registry=registry)
    report.update(candidate_image=args.image, candidate_source_commit=args.commit,
                  baseline_sha256=args.baseline_sha256,
                  campaign_pins=[dict(root=r, sha256=s) for r,s in args.campaign],
                  batch_count=len(batches))
    with args.output.open("x") as f:
        json.dump(report, f, sort_keys=True, indent=2)
        f.write("\n")
    print("P0", "PASS" if report["p0_pass"] else "NOT_PASSED",
          "observed", report["observed"], "sample errors", report["sample_errors"])
    return 0 if report["p0_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
