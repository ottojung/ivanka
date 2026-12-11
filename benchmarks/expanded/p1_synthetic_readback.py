"""Join same-image guarded synthetic attempts to immutable original rivals.

A partial campaign is resumable from its explicitly missing case IDs. Never
choose among duplicate measurements or mix experimental source/image versions.
No container, source or original-result mutation occurs in this readback.
"""
import argparse
import json
from pathlib import Path
import re

from .gate import BASELINES, summarize_gate
from .gate_metrics import RAM_ORIGIN, complete_ram, sample_bounds, p1_bounds, successful, execution_successful, ram_bounds
from .gate_ram_evidence import attach_resources
from .micall_dominant import MULTITRUTH_SCORE_ORIGIN, evaluate_final_alignment
from .p1_full464_controller import (
    DEFAULT_DATA, DEFAULT_FROZEN, DEFAULT_TIMER, ORIGINAL_IVANKA_IMAGE, PINS,
    assemble_row, assert_reference_blind, input_fingerprint,
    load_frozen, sha256, verify_case_hashes,
)
from .p1_synthetic_cohort import terminal_cid

DEFAULT_RESOURCES = "/workspace/micall-frozen-seven-20261117/phase-resources"


def read(path):
    return json.loads(Path(path).read_text())


def validate_batch(root, source, image, known, frozen_hash, *, require_sealed=False):
    """Read only the explicit manifest and append-only terminal result rows."""
    root = Path(root)
    prepared = root / "prepared_manifest.json"
    if require_sealed:
        if (not root.is_absolute() or root.resolve() != root
                or any(not p.is_file() or p.is_symlink() for p in
                       (prepared, root / "results.jsonl", root / "summary.json"))):
            raise ValueError("qualification requires a sealed batch")
    manifest = read(prepared)
    selected = manifest["explicit_case_list"]
    if (manifest["candidate_source_commit"] != source
            or manifest["candidate_image"] != image
            or manifest["candidate_image_contract"]["image_digest"] != image
            or manifest["truth_used_at_assembly_time"] is not False
            or not manifest["shared_px_boundary"]["shared"]
            or not selected or len(set(selected)) != len(selected)
            or not set(selected) <= set(known)):
        raise ValueError("batch manifest source/image/roster differs")
    rows = [json.loads(line) for line in (root / "results.jsonl").read_text().splitlines()
            if line.strip()]
    observed = [row["case_id"] for row in rows]
    if len(set(observed)) != len(observed) or observed != selected[:len(observed)]:
        raise ValueError("batch rows differ from planned prefix")
    summary_path = root / "summary.json"
    if summary_path.is_file():
        summary = read(summary_path)
        if (summary["prepared_manifest_sha256"] != sha256(prepared)
                or summary["frozen_results_sha256"] != frozen_hash
                or summary["cases_completed"] != observed):
            raise ValueError("batch summary differs from receipt rows")
        if require_sealed and (summary.get("spawned") is not True
                               or summary.get("cases_selected") != selected
                               or observed != selected):
            raise ValueError("qualification requires a completed batch")
    return rows


def verify_identity(root, row, source, image, data, hashes):
    """Verify input, image and case receipt independently of execution."""
    name = row["case_id"]
    folder = Path(root) / name
    case_dir = Path(data) / name
    result = row["result"]
    if (read(folder / "case.json") != row
            or row["candidate_source_commit"] != source
            or row["candidate_image"] != image or result["sha256"] != image
            or result["truth_used_at_assembly_time"] is not False
            or row["case_hashes"] != hashes
            or row["input_sha256"] != input_fingerprint(hashes)):
        raise ValueError(f"{name}: case receipt source or input differs")
    manifest = read(case_dir / "manifest.json")
    if manifest["sha256"] != hashes:
        raise ValueError(f"{name}: case manifest differs")
    verify_case_hashes(case_dir, hashes)
    source_hashes = result["source_hashes"]
    if (source_hashes["image_id"] != image
            or any(source_hashes.get(k) != v for k, v in hashes.items())):
        raise ValueError(f"{name}: source binding differs")
    return folder, case_dir, manifest, result, source_hashes


# A watchdog can withdraw after the launcher started a real container. Such a
# row is a failed terminal execution, not an admission refusal, but only exact
# CID teardown proof in both records may route it to the terminal verifier.
WATCHDOG_WITHDRAWAL_REASONS = frozenset({"watchdog_failed", "watchdog_unavailable"})

PRELAUNCH_REFUSAL_REASONS = frozenset({
    "watchdog_failed", "stop_owner_unauthorized", "lock_unavailable",
    "global_stop", "parallel_capacity_unavailable",
    "parallel_peer_identity_lost", "parallel_unknown_active_lease",
    "parallel_duplicate_lease", "watchdog_unavailable", "watchdog_unbound",
    "parallel_spawn_authority_unavailable", "binding_unavailable",
})


def pre_spawn_abort(result):
    """Recognize a pre-command abort in the runner receipt.

    A spawn failure is not a refusal by itself: the launcher may have created
    a container before raising. The runner sets its command before invoking
    the launcher, so an empty argv is necessary in addition to both absent
    cidfile reads. The caller checks the complete receipt and directory.
    This classification does not release the active lease. A historical
    receipt without the abort remains unproven.
    """
    if result.get("argv") != []:
        return None
    abort = (result.get("guard_result") or {}).get("startup_abort")
    if not isinstance(abort, dict):
        return None
    if (abort.get("event") != "startup_abort"
            or abort.get("reason") != "spawn_failed"
            or abort.get("lease_state") != "active_unreleased"
            or "cid" in abort or "teardown" in abort
            or "launcher_teardown_error" in abort
            or abort.get("late_cid") != "absent"
            or abort.get("late_cid_after_reap") != "absent"):
        return None
    return abort


def prelaunch_refusal_reason(row):
    """Return a recognized pre-spawn refusal reason, or None.

    A watchdog withdrawal reason is only a refusal when there is no exact CID
    teardown proof showing a real container was started. spawn_failed is only a
    refusal when the startup abort and empty command identify a pre-command failure.
    """
    result = row.get("result") or {}
    guard = row.get("guard") or {}
    reason = result.get("error")
    if (guard.get("status") != "fail_closed"
            or (reason not in PRELAUNCH_REFUSAL_REASONS
                and reason != "spawn_failed")):
        return None
    if reason == "spawn_failed":
        return reason if pre_spawn_abort(result) is not None else None
    started = result.get("guard_result") or {}
    if (reason in WATCHDOG_WITHDRAWAL_REASONS and result.get("argv")
            and guard.get("teardown") and started.get("teardown") == guard["teardown"]
            and started.get("cid") == guard["teardown"].get("cid")):
        terminal_cid(row)
        return None
    return reason


def verify_prelaunch_refusal_evidence(folder, row, source_hashes, hashes, reason):
    """Require exact no-spawn evidence for an already-identified refusal.

    A refusal is not a measurement: no command, CID, lease, timing, score,
    or process evidence is permitted, and the case dir contains only the
    receipt and bad_cycles.csv bound by source hashes. The sole exception is
    the bounded startup-abort record of a pre-command failure.
    """
    result = row.get("result") or {}
    guard = row.get("guard") or {}
    if (result.get("status") != "failed"
            or result.get("error") != reason
            or result.get("guard_error") != reason
            or result.get("argv") != [] or result.get("score") is not None
            or result.get("per_truth") != {}
            or (result.get("guard_result") is not None
                and not (reason == "spawn_failed" and pre_spawn_abort(result)))
            or any(result.get(k) is not None for k in (
                "exit_code", "returncode", "guard_teardown_error",
                "container_dead", "teardown", "peak_sampled_rss_bytes",
                "kernel_accounting", "final_dominant"))
            or any(guard.get(k) is not None for k in (
                "lease", "deadline_utc", "teardown", "peak_rss",
                "rss_sample_scope", "kernel_enforcement", "stop_retired_by"))
            or guard.get("heartbeat") != "guard_owned_real_emitter"
            or set(source_hashes) != set(hashes) | {"image_id", "bad_cycles.csv"}
            or set(p.name for p in folder.iterdir()) != {"case.json", "bad_cycles.csv"}
            or sha256(folder / "bad_cycles.csv") != source_hashes["bad_cycles.csv"]):
        raise ValueError(f"{row.get('case_id')}: ambiguous admission refusal")


def prelaunch_refusal(root, row, source, image, data, hashes):
    """Recognize only the runner's terminal pre-spawn admission refusals.

    No command, CID, lease, timing, or process evidence is permitted. This
    is not a measured assembler failure or a substitute for teardown proof.
    Any ambiguous/started attempt must pass the normal terminal verifier.
    """
    reason = prelaunch_refusal_reason(row)
    if reason is None:
        return None
    folder, _, _, result, source_hashes = verify_identity(
        root, row, source, image, data, hashes)
    verify_prelaunch_refusal_evidence(folder, row, source_hashes, hashes, reason)
    return {"case": row["case_id"], "reason": reason + "_prelaunch",
            "case_sha256": sha256(folder / "case.json"),
            "batch": str(Path(root).resolve())}


def verify_terminal_command(result, case_dir, folder, image):
    """For qualification bind the actual reads, output and pinned timer mounts."""
    from .p1_bounded_pilot_runner import build_command
    command = result["argv"]
    cpus = [x for x in command if x.startswith("--cpus=")]
    if (len(cpus) != 1 or not re.fullmatch(r"--cpus=[1-9][0-9]*", cpus[0])
            or command.count("--cidfile") != 1 or command.count("--name") != 1):
        raise ValueError("invalid terminal command identity")
    timer = Path(DEFAULT_TIMER)
    if sha256(timer) != PINS["inside_container_timing.py"]:
        raise ValueError("qualification timer pin differs")
    cidfile = command[command.index("--cidfile") + 1]
    expected = build_command(case_dir, folder, image, timer, result["container_name"],
                             cidfile, threads=int(cpus[0].split("=")[1]))
    if command != expected:
        raise ValueError("terminal command differs from bound integrated invocation")


def verify_row(root, row, source, image, data, hashes, *, require_sealed=False):
    """Independently prove the case identity, teardown, and actual score."""
    folder, case_dir, manifest, result, source_hashes = verify_identity(
        root, row, source, image, data, hashes)
    name = row["case_id"]
    terminal_cid(row)
    if not {"argv.json", "podman.log"} <= set(source_hashes):
        raise ValueError(f"{name}: missing command/log evidence")
    for key in ("argv.json", "podman.log", "timing.json", "bad_cycles.csv"):
        if key in source_hashes and sha256(folder / key) != source_hashes[key]:
            raise ValueError(f"{name}: {key} hash differs")
    if result["argv"] != read(folder / "argv.json"):
        raise ValueError(f"{name}: assembly argv differs")
    assert_reference_blind(result["argv"])
    if image not in result["argv"]:
        raise ValueError(f"{name}: assembly argv image differs")
    sealed = folder / "terminal_evidence.json"
    if require_sealed:
        verify_terminal_command(result, case_dir, folder, image)
        from benchmarks.retained_artifacts import _load_sealed_evidence, RetentionGateError
        if folder.resolve() != folder or any(p.is_symlink() for p in
                (folder / "case.json", folder / "argv.json", folder / "podman.log")):
            raise ValueError(f"{name}: qualification evidence has a symlink")
        try:
            receipt = _load_sealed_evidence(sealed, source_hashes)
        except RetentionGateError as exc:
            raise ValueError(f"{name}: qualification terminal is not sealed") from exc
        if result["status"] == "success":
            outputs = receipt.get("metrics", {}).get("outputs", {})
            if outputs.get("conseq.csv", {}).get("sha256") != result["final_dominant"]["conseq_csv_sha256"]:
                raise ValueError(f"{name}: seal does not bind covered score")
        elif receipt.get("failure") != {"error": result.get("error"), "exit_code": result.get("exit_code")}:
            raise ValueError(f"{name}: seal does not bind failure")
    if sealed.exists():
        receipt = read(sealed)
        if ((folder / "terminal_evidence.json.sha256").read_text().strip() != sha256(sealed)
                or receipt["candidate"] != result or receipt["guard"] != row["guard"]
                or receipt["case_sha256"] != sha256(folder / "case.json")):
            raise ValueError(f"{name}: sealed evidence differs")
    if result["status"] == "success":
        if (row["guard"]["status"] != "completed"
                or result["container_dead"] is not True
                or result["score_origin"] != MULTITRUTH_SCORE_ORIGIN):
            raise ValueError(f"{name}: invalid successful terminal")
        measured = evaluate_final_alignment(
            manifest, case_dir / manifest["hidden_truth_file"], folder)
        if (measured["score"] != result["score"]
                or measured["source"]["per_truth"] != result["per_truth"]
                or measured["source"]["conseq_csv_sha256"]
                != result["final_dominant"]["conseq_csv_sha256"]):
            raise ValueError(f"{name}: final MAX score differs")
    elif result["status"] != "failed" or result["score"] is not None or not result.get("error"):
        raise ValueError(f"{name}: invalid failure receipt")
    # Older guarded pilot receipts recorded both matching samples without
    # the newer explicit origin. Derive it only from the exact same scope.
    guard = row["guard"]
    peak = guard.get("peak_rss")
    comparable = (guard["status"] == "completed" and type(peak) is int and peak > 0
                  and result.get("peak_sampled_rss_bytes") == peak
                  and result.get("rss_sample_scope") == guard.get("rss_sample_scope")
                  == "whole_container_process_tree")
    if result.get("ram_origin") == RAM_ORIGIN and not comparable:
        raise ValueError(f"{name}: claimed RAM origin differs from guard")
    return {**result, **({"ram_origin": RAM_ORIGIN} if comparable else {})}


def sample_progress(records, resources=None, *, weighted=False, historical_covered=False, inventory=None, project=True):
    """Describe the measured subset, never certify the incomplete cohort."""
    from benchmarks.weighted_alignment import MINIMUM, WEIGHTED, covered_arm, row_weight, summarize_candidate
    counters = {"pass_available_bounds": 0, "fail_available_bounds": 0,
                "unresolved_all_failed": 0, "unresolved_no_rivals": 0,
                "unresolved_alignment_unavailable": 0}
    pairs = {tool: {"alignment": 0, "ram": 0} for tool in BASELINES}
    per_case, families = [], {}
    ram_complete = 0
    if not historical_covered and project:
        from .p1_raw_readback import project_rows
        records=project_rows(records,inventory=inventory)
    for row in attach_resources(records, resources or {}):
        name, arms = row["id"], row["results"]
        if not historical_covered:
            arms = {t: covered_arm(a, "synthetic") for t, a in arms.items()}
        candidate = arms.get("ivanka")
        rivals = {tool: arms[tool] for tool in BASELINES
                  if successful(arms.get(tool))}
        errors = []
        minimum, scores = None, {}
        ram_rivals = {tool: arms[tool] for tool in BASELINES
                      if execution_successful(arms.get(tool))}
        measured_ram = execution_successful(candidate) and complete_ram(candidate, ram_rivals, BASELINES)
        if measured_ram:
            for tool in ram_rivals:
                pairs[tool]["ram"] += 1
        if successful(candidate):
            from .gate_metrics import weighted_bounds
            bounds = sample_bounds if historical_covered else weighted_bounds if weighted else p1_bounds
            errors = bounds(name, candidate, rivals,
                            multi=row.get("alignment_revision") not in ("hxb2_count_mixture_jaccard_v1","raw_multitruth_exclusive_alignment_v1"),
                            competitors=BASELINES, ram_rivals=ram_rivals)
            if weighted:
                try:
                    minimum, scores = row_weight(arms, row.get("input_sha256"))
                except (ValueError, TypeError, ArithmeticError):
                    errors.append(name + ":invalid_unmapped_weight_evidence")
                if rivals and not scores:
                    errors.append(name + ":weight_denominator_unavailable")
            if not weighted or scores:
                for tool in rivals:
                    pairs[tool]["alignment"] += 1
            status = ("fail_available_bounds" if errors else
                      "pass_available_bounds" if rivals else "unresolved_no_rivals")
        elif execution_successful(candidate):
            errors = ram_bounds(name, candidate, ram_rivals, BASELINES)
            status = "fail_available_bounds" if errors else "unresolved_alignment_unavailable"
        elif rivals or not isinstance(candidate, dict) or candidate.get("status") != "failed":
            errors = [name + ":candidate_not_success"]
            status = "fail_available_bounds"
        else:
            status = "unresolved_all_failed"
        counters[status] += 1
        ram_complete += int(measured_ram)
        family = families.setdefault(row["family"], dict.fromkeys(counters, 0))
        family[status] += 1
        weighted_detail = {MINIMUM: minimum, WEIGHTED: scores} if weighted else {}
        per_case.append({"id": name, "family": row["family"], **weighted_detail,
                         "status": status, "errors": errors,
                         "available_rivals": list(rivals),
                         "complete_ram": measured_ram})
    return {"scope": "measured_per_sample_bounds_only",
            "counts": counters, "complete_ram_rows": ram_complete,
            "paired_observation_counts": pairs, "families": families,
            "cases": per_case,
            **({"candidate_weighted_alignment": summarize_candidate(per_case)} if weighted else {}),
            "note": "Partial measurements do not establish cohort-wide dominance or qualification."}


def collect(batches, source, image, *, data=DEFAULT_DATA, frozen=DEFAULT_FROZEN,
            resources=None, evaluate=True, historical_covered=False, admission_registry=None,
            require_sealed=False):
    """Return one same-image observed matrix and its missing cases."""
    if (not re.fullmatch(r"[0-9a-f]{40}", source)
            or not re.fullmatch(r"[0-9a-f]{64}", image)
            or image == ORIGINAL_IVANKA_IMAGE):
        raise ValueError("exact non-frozen candidate source/image required")
    data = Path(data)
    cohort_path = data / "cohort.json"
    if sha256(cohort_path) != PINS["cohort.json"]:
        raise ValueError("cohort hash differs")
    cohort = read(cohort_path)
    known = {row["id"]: row["sha256"] for row in cohort["cases"]}
    if len(known) != 464:
        raise ValueError("464 canonical cases required")
    original, frozen_hash = load_frozen(frozen, PINS["phase-synthetic464/results.jsonl"], known)
    matrix = {}
    refusals = []
    for root in batches:
        rows = validate_batch(root, source, image, known, frozen_hash, require_sealed=require_sealed)
        for index, row in enumerate(rows):
            name = row["case_id"]
            if name in matrix:
                raise ValueError(f"{name}: duplicate same-image measurement")
            refusal = prelaunch_refusal(root, row, source, image, data, known[name])
            if refusal is not None:
                if index != len(rows) - 1 or (Path(root) / "summary.json").exists():
                    raise ValueError(f"{name}: refusal must terminate interrupted batch")
                refusals.append(refusal)
                continue
            candidate = verify_row(root, row, source, image, data, known[name], require_sealed=require_sealed)
            control = original[name]
            matrix[name] = assemble_row(
                name, candidate, control, frozen_hash, known[name],
                control["truth_validation"], control["family"], source, image)
    remaining = sorted(set(known) - set(matrix))
    records = [matrix[n] for n in sorted(matrix)]
    summary = {
        "schema": "ivanka.p1.guarded-synthetic-readback.v1",
        # Non-evaluating reconstruction is the immutable pre-migration batch
        # receipt contract. Do not relabel it: selected-lane readers compare
        # the complete reconstructed summary with the sealed original.
        "alignment_revision": ("historical_covered" if historical_covered else
                               "hybrid_raw_multitruth_final_v1" if evaluate else
                               "covered_unweighted_p1_v1"),
        "candidate_source_commit": source, "candidate_image": image,
        "cohort_sha256": PINS["cohort.json"], "frozen_results_sha256": frozen_hash,
        "attempted": len(records), "successful": sum(
            r["results"]["ivanka"]["status"] == "success" for r in records),
        "remaining": remaining, "all_attempted": not remaining,
        "release_qualified": False,
        "prelaunch_refusals": refusals,
        "sample_progress": sample_progress(records, resources, historical_covered=historical_covered,project=evaluate),
    }
    if not remaining and evaluate:
        if resources is None:
            from assembler_bench.resource_peak import load
            resources = load(Path(DEFAULT_RESOURCES))
        summary["synthetic_gate"] = summarize_gate(
            records, resources=resources, cohorts=("synthetic",), historical_covered=historical_covered,
            admission_registry=admission_registry)
    return records, summary


def main(argv=None):
    import sys
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--uncovered" in argv:
        from .p1_uncovered_readback import main as uncovered_main
        argv.remove("--uncovered")
        return uncovered_main(argv)
    historical_covered = "--historical-covered" in argv
    if historical_covered:
        argv.remove("--historical-covered")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True)
    parser.add_argument("--image", required=True)
    parser.add_argument("--batch", action="append", default=[])
    parser.add_argument("--data", default=DEFAULT_DATA)
    parser.add_argument("--frozen", default=DEFAULT_FROZEN)
    parser.add_argument("--resources", default=DEFAULT_RESOURCES)
    parser.add_argument("--admission-registry", type=Path)
    parser.add_argument("--admission-registry-sha256")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    resources = None
    if args.resources:
        from assembler_bench.resource_peak import load
        resources = load(Path(args.resources))
    from .p1_admission import AdmissionRegistry
    admission = AdmissionRegistry.optional(args.admission_registry, args.admission_registry_sha256)
    records, summary = collect(args.batch, args.source, args.image,
                               data=args.data, frozen=args.frozen, resources=resources,
                               historical_covered=historical_covered, admission_registry=admission)
    args.out.mkdir(parents=True, exist_ok=False)
    with (args.out / "matrix.jsonl").open("x") as handle:
        for row in records:
            handle.write(json.dumps(row, sort_keys=True) + "\n")
    with (args.out / "summary.json").open("x") as handle:
        json.dump(summary, handle, indent=2, sort_keys=True)
        handle.write("\n")
    print("P1 same-image attempts", summary["attempted"], "remaining", len(summary["remaining"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
