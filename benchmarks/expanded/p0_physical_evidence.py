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


def batch_rows(root, image, commit, *, scorer=score_final_max, roster=ROSTER):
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
        if cid == alias or alias not in roster or (root / cid).is_symlink():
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


def missing_staged_input(row, batch):
    """Recognize only an otherwise completed arm with a deleted staged mate.

    No digest drift, arbitrary file error, nonzero exit, or failed resource
    guard can enter this route. The original failure remains immutable.
    """
    arm, guard = row["result"], row["guard"]
    error = arm.get("error")
    if (not isinstance(error, str) or guard.get("status") != "completed"
            or arm.get("exit_code") != 0 or arm.get("returncode") != 0
            or arm.get("container_dead") is not True
            or arm.get("score") is not None
            or arm.get("guard_error") is not None):
        return None
    from .calibration_execution import MATES
    hashes = row["case_hashes"]
    source = arm.get("source_hashes", {})
    if set(hashes) != set(MATES) or any(source.get(m) != hashes[m] for m in MATES):
        return None
    # The runner uses this exact batch-local staged input path. No arbitrary
    # exception text qualifies; byte mismatch errors stay unresolved.
    for mate in MATES:
        path = batch / "physical-inputs" / row["case_id"] / mate
        if error == f"post_score_input_drift:[Errno 2] No such file or directory: '{path}'":
            return mate
    return None


def failure_retry_plan(batches, image, commit, *, scorer=score_final_max,
                       include_missing_inputs=False):
    """List teardown-proven infrastructure failures; never retry a success."""
    rows = []
    for batch in batches:
        batch = Path(batch).resolve()
        for alias, fingerprint, arm in batch_rows(batch, image, commit, scorer=scorer):
            if arm.get("status") != "failed":
                continue
            case_path = batch / ("physical-canary-" + alias) / "case.json"
            row = read_json(case_path)
            guard = row["guard"]
            reason = None
            if (guard.get("status") == "fail_closed"
                    and arm.get("error") == "identity_lost"
                    and arm.get("guard_error") == "identity_lost"
                    and arm.get("score") is None
                    and arm.get("exit_code") is None
                    and arm.get("returncode") is None):
                reason = "identity_lost"
            elif include_missing_inputs and missing_staged_input(row, batch) is not None:
                reason = "missing_staged_input_after_success"
            if reason is None:
                continue
            proof = {"alias": alias, "input_sha256": fingerprint,
                     "batch": str(batch), "case_sha256": sha256(case_path),
                     "cid": guard["teardown"]["cid"], "reason": reason}
            if reason != "identity_lost":
                proof["missing_mate"] = missing_staged_input(row, batch)
            rows.append(proof)
    if len({r["alias"] for r in rows}) != len(rows):
        raise ValueError("duplicate failure retry proposal")
    return rows


def identity_failure_retry_plan(batches, image, commit, *, scorer=score_final_max):
    """Historical narrow interface; keep identity-only callers unchanged."""
    return failure_retry_plan(batches, image, commit, scorer=scorer)


def recover_failures(rows, plan, retries, image, commit, *,
                     scorer=score_final_max, include_missing_inputs=False):
    """Replace only explicitly authorized, verified failed attempts.

    Preserve both receipts; require a fresh same-image, same-input successful
    retry. A failed retry stays separate and never becomes gate evidence.
    """
    by_alias = {r["id"]: r for r in rows}
    approved = {r["alias"]: r for r in plan}
    if len(approved) != len(plan):
        raise ValueError("duplicate retry authorization")
    recovered = []
    for batch, pin in retries:
        batch = Path(batch)
        if sha256(batch / "results.jsonl") != pin:
            raise ValueError("retry ledger digest differs")
        arms = list(batch_rows(batch, image, commit, scorer=scorer))
        if len(arms) != 1:
            raise ValueError("retry must be a singleton")
        alias, fingerprint, arm = arms[0]
        proof = approved.pop(alias, None)
        if proof is None or alias not in by_alias:
            raise ValueError("retry lacks an original infrastructure failure")
        old_batch = Path(proof["batch"])
        if failure_retry_plan([old_batch], image, commit, scorer=scorer,
                              include_missing_inputs=include_missing_inputs) != [proof]:
            raise ValueError("original failure proof differs")
        old = by_alias[alias]
        original = list(batch_rows(old_batch, image, commit, scorer=scorer))
        if (len(original) != 1 or original[0][2] != old["results"]["ivanka"]
                or fingerprint != proof["input_sha256"]
                or fingerprint != old["input_sha256"]
                or not successful(arm)):
            raise ValueError("retry is not a successful same-input recovery")
        new_case = read_json(batch / ("physical-canary-" + alias) / "case.json")
        if new_case["guard"]["teardown"]["cid"] == proof["cid"]:
            raise ValueError("retry reused original container")
        by_alias[alias] = {**old, "results": {**old["results"], "ivanka": arm}}
        recovered.append({**proof, "retry_batch": str(batch.resolve()),
                          "retry_ledger_sha256": pin,
                          "retry_case_sha256": sha256(batch / ("physical-canary-" + alias) / "case.json")})
    return [by_alias[k] for k in sorted(by_alias)], recovered


def recover_identity_failures(rows, plan, retries, image, commit, *, scorer=score_final_max):
    return recover_failures(rows, plan, retries, image, commit, scorer=scorer)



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

def add_recovery_arguments(parser):
    """Use the same explicit recovery arguments in every physical readback."""
    parser.add_argument("--identity-retry", action="append", nargs=2, default=[],
                        metavar=("BATCH","RESULTS_SHA256"))
    parser.add_argument("--infrastructure-retry", action="append", nargs=2, default=[],
                        metavar=("BATCH","RESULTS_SHA256"),
                        help="exact successful recovery of a missing staged input")
    parser.add_argument("--collateral-incident", nargs=5, default=None,
                        metavar=("PROPOSAL", "PROPOSAL_SHA256", "SNAPSHOT", "LEASE_SHA256", "WATCHDOG_SHA256"))
    parser.add_argument("--collateral-reviewer", default=None)
    parser.add_argument("--collateral-retry", action="append", nargs=2, default=[],
                        metavar=("BATCH","RESULTS_SHA256"))

    parser.add_argument("--scratch-incident", nargs=2, default=None, metavar=("PROPOSAL", "SHA256"))
    parser.add_argument("--scratch-reviewer", default=None)
    parser.add_argument("--scratch-retry", nargs=2, default=None, metavar=("BATCH", "RESULTS_SHA256"))

    parser.add_argument("--exited-member-incident", nargs=5, default=None,
                        metavar=("PROPOSAL", "PROPOSAL_SHA256", "SNAPSHOT", "LEASE_SHA256", "WATCHDOG_SHA256"))
    parser.add_argument("--exited-member-reviewer", default=None)
    parser.add_argument("--exited-member-retry", nargs=2, default=None, metavar=("BATCH", "RESULTS_SHA256"))

    parser.add_argument("--rss-collateral-incident", nargs=5, default=None,
                        metavar=("PROPOSAL", "PROPOSAL_SHA256", "SNAPSHOT", "LEASE_SHA256", "WATCHDOG_SHA256"))
    parser.add_argument("--rss-collateral-reviewer", default=None)
    parser.add_argument("--rss-collateral-retry", action="append", nargs=2, default=[],
                        metavar=("BATCH", "RESULTS_SHA256"))


def recover_readback(rows, batches, args, parser):
    """Revalidate the original and recovered receipts, never infer a retry."""
    all_failures = failure_retry_plan(batches, args.image, args.commit, include_missing_inputs=True)
    plan = [p for p in all_failures if p["reason"] == "identity_lost"]
    rows, recovered = recover_identity_failures(rows, plan, args.identity_retry,
                                                args.image, args.commit)
    infrastructure = [p for p in all_failures if p["reason"] != "identity_lost"]
    rows, input_recovered = recover_failures(rows, infrastructure,
        args.infrastructure_retry, args.image, args.commit, include_missing_inputs=True)
    collateral_recovered = []
    if any((args.collateral_incident, args.collateral_reviewer, args.collateral_retry)):
        if not all((args.collateral_incident, args.collateral_reviewer, args.collateral_retry)):
            parser.error("collateral recovery requires explicit pinned incident, review and retry")
        from .p0_watchdog_collateral import recover_reviewed
        incident, incident_sha, snapshot, lease_sha, watchdog_sha = args.collateral_incident
        rows, collateral_recovered = recover_reviewed(
            rows, batches, args.image, args.commit, incident=incident, incident_sha=incident_sha,
            snapshot=snapshot, lease_sha=lease_sha, watchdog_sha=watchdog_sha,
            reviewer=args.collateral_reviewer, retries=args.collateral_retry)
    scratch_recovered = []
    if any((args.scratch_incident, args.scratch_reviewer, args.scratch_retry)):
        if not all((args.scratch_incident, args.scratch_reviewer, args.scratch_retry)):
            parser.error("scratch recovery requires explicit pinned incident, review and retry")
        from .p0_scratch_loss import recover_reviewed
        incident, pin = args.scratch_incident
        rows, scratch_recovered = recover_reviewed(rows, batches, args.image, args.commit,
            incident=incident, incident_sha=pin, reviewer=args.scratch_reviewer, retry=args.scratch_retry)
    exited_recovered = []
    if any((args.exited_member_incident, args.exited_member_reviewer, args.exited_member_retry)):
        if not all((args.exited_member_incident, args.exited_member_reviewer, args.exited_member_retry)):
            parser.error("exited-member recovery requires pinned incident, review and retry")
        from .p0_exited_member_incident import recover_reviewed
        incident, pin, snapshot, lease_sha, watchdog_sha = args.exited_member_incident
        rows, exited_recovered = recover_reviewed(
            rows, batches, args.image, args.commit, incident=incident, incident_sha=pin,
            snapshot=snapshot, lease_sha=lease_sha, watchdog_sha=watchdog_sha,
            reviewer=args.exited_member_reviewer, retry=args.exited_member_retry)
    rss_recovered = []
    if any((args.rss_collateral_incident, args.rss_collateral_reviewer, args.rss_collateral_retry)):
        if not all((args.rss_collateral_incident, args.rss_collateral_reviewer, args.rss_collateral_retry)):
            parser.error("RSS collateral recovery requires pinned incident, review and retry")
        from .p0_rss_collateral import recover_reviewed
        incident, pin, snapshot, lease_sha, watchdog_sha = args.rss_collateral_incident
        rows, rss_recovered = recover_reviewed(
            rows, batches, args.image, args.commit, incident=incident, incident_sha=pin,
            snapshot=snapshot, lease_sha=lease_sha, watchdog_sha=watchdog_sha,
            reviewer=args.rss_collateral_reviewer, retries=args.rss_collateral_retry)
    return rows, dict(identity_failure_retry_proposals=plan,
                      identity_failure_recoveries=recovered,
                      missing_input_retry_proposals=infrastructure,
                      missing_input_recoveries=input_recovered,
                      reviewed_collateral_recoveries=collateral_recovered,
                      reviewed_scratch_loss_recoveries=scratch_recovered,
                      reviewed_exited_member_recoveries=exited_recovered,
                      reviewed_rss_collateral_recoveries=rss_recovered)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", required=True, type=Path)
    parser.add_argument("--baseline-sha256", required=True)
    parser.add_argument("--batch", action="append", default=[], type=Path)
    parser.add_argument("--campaign", action="append", nargs=2, default=[], metavar=("ROOT","SHA256"))
    add_recovery_arguments(parser)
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
    rows = join(args.baseline, args.baseline_sha256, batches, args.image, args.commit)
    rows, recovery = recover_readback(rows, batches, args, parser)
    report = evaluate(rows, weight_registry=registry)
    report.update(recovery)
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
