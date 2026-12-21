"""Independent, read-only verification of guarded calibrated-input witnesses.

Every output must be re-scored from retained files; metadata alone cannot
admit a replacement. A partial campaign does not certify a full cohort.
"""
import argparse
import json
import math
from pathlib import Path

from .p1_admission import ROSTER, assess
from benchmarks.uncovered_scoring import evaluate
from . import calibration_execution as execution
from . import calibration_rival as rivals
from . import p1_synthetic_readback as historical
from . import rival_ram_remeasure
from .p1_bounded_pilot_runner import build_command
from .p1_full464_controller import DEFAULT_DATA, DEFAULT_TIMER, PINS, sha256
from .p1_synthetic_cohort import terminal_cid

SCHEMA = "ivanka.synthetic.calibration-readback.v1"


def require(value, message):
    if not value:
        raise ValueError(message)


def verify_successful_outputs(folder, outputs):
    """Allow the bounded extra retention roster; verify logical bytes."""
    from benchmarks.retention_policy import TABLES, RAW_ASSEMBLY_FILES
    from benchmarks.compressed_tables import logical_digest
    required = {"conseq.csv", "conseq_all.csv"}
    require(required <= set(outputs) <= TABLES | RAW_ASSEMBLY_FILES,
            "sealed successful output roster differs")
    for name, meta in outputs.items():
        require(logical_digest(folder/name)[0] == meta["sha256"],
                "retained sealed output differs")


def campaign_identity(campaign, *, tool, source, image, plan_sha, receipt_sha):
    require(tool in ROSTER and campaign.get("schema") == "ivanka.core.parallel-campaign.v1"
            and campaign.get("armed") is True
            and campaign.get("candidate_image") == image
            and campaign.get("candidate_source_commit") == source
            and campaign.get("calibration_plan_sha256") == plan_sha
            and campaign.get("receipt_sha256") == receipt_sha
            and campaign.get("calibration_rival") == (None if tool == "ivanka" else tool),
            "campaign identity differs from operator pins")
    selected = campaign["explicit_case_list"]
    require(selected and len(selected) == len(set(selected)), "empty or duplicate campaign roster")
    if tool != "ivanka":
        rivals.verify_attested_identity(tool,image,source,digest=receipt_sha)
    return selected


def check_prepared(home, campaign, case, plan, *, tool):
    """Check preflight, request and fresh execution preparation agree."""
    root = home / "result"
    check = execution.read(home / "check/prepared_manifest.json")
    request = execution.read(home / "request.json")
    manifest = execution.read(root / "prepared_manifest.json")
    require(request["prepared_manifest_sha256"] == sha256(home / "check/prepared_manifest.json")
            and request["case"] == case
            and request["owner"] == campaign["owner"] + "-" + case
            and request["parallel_contract"] == campaign["parallel_contract"],
            "request does not bind preflight")
    check["paths"]["evidence_root"] = str(root.resolve())
    require(check == manifest and manifest["paths"]["evidence_root"] == str(root.resolve()),
            "prepared execution differs from check")
    binding = None if tool == "ivanka" else {
        "tool": tool, "attestation_sha256": campaign["receipt_sha256"]}
    require(manifest["candidate_image"] == campaign["candidate_image"]
            and manifest["candidate_source_commit"] == campaign["candidate_source_commit"]
            and manifest["candidate_image_contract"]["image_digest"] == campaign["candidate_image"]
            and manifest.get("calibration_rival") == binding
            and manifest["calibration"] == plan
            and manifest["explicit_case_list"] == [case]
            and manifest["owner"] == request["owner"]
            and manifest["parallel_contract"] == campaign["parallel_contract"]
            and manifest["truth_used_at_assembly_time"] is False
            and manifest["calibration_no_rival_reuse"] is True
            and manifest["shared_px_boundary"]["shared"] is True,
            "execution manifest does not bind calibrated input and tool")
    if binding is not None:
        c = manifest["candidate_image_contract"]
        if tool in rivals.PX_TOOLS:
            expected = rivals.verify_attested_identity(tool,campaign["candidate_image"],
                campaign["candidate_source_commit"],digest=campaign["receipt_sha256"])
            require(c == expected and manifest["added_layer_evidence"] is None,
                    "PX calibration comparator contract differs")
        else:
            require(c["kind"] == "frozen_calibration_comparator" and c["tool"] == tool
                    and c["attestation_sha256"] == campaign["receipt_sha256"]
                    and c["source_commit"] == campaign["candidate_source_commit"]
                    and manifest["added_layer_evidence"] is None,
                    "frozen comparator contract differs")
    return binding


def verify_attempt(home, campaign, case, plan, *, tool, timer=Path(DEFAULT_TIMER)):
    """Verify an attempt from input bytes to independently re-evaluated outputs."""
    root = home / "result"
    folder = root / case
    if not (folder / "case.json").is_file():
        return None
    binding = check_prepared(home, campaign, case, plan, tool=tool)
    row = execution.read(folder / "case.json")
    entry = plan["cases"][case]
    allowed = entry.get("tools")
    require(allowed is None or tool in allowed,
            "calibration plan does not authorize this tool")
    expected = {"plan_sha256": plan["plan_sha256"], **entry}
    if binding is not None:
        expected["frozen_rival"] = binding
    require(row.get("calibration") == expected and row["case_id"] == case
            and row["role"] == "calibration", "terminal calibration identity differs")
    source, image = campaign["candidate_source_commit"], campaign["candidate_image"]
    data = Path(plan["candidate_root"])
    hashes = entry["candidate_sha256"]
    if not (folder / "terminal_evidence.json.sha256").is_file():
        # A real, currently sealing result may have case.json already.
        refusal = historical.prelaunch_refusal(root, row, source, image, data, hashes)
        return None if refusal is None else {"status": "deferred", **refusal}
    if not (root / "summary.json").is_file():
        return None
    raw_rows = [json.loads(line) for line in (root / "results.jsonl").read_text().splitlines() if line.strip()]
    require(raw_rows == [row], "append-only result differs from terminal case")
    summary = execution.read(root / "summary.json")
    require(summary["prepared_manifest_sha256"] == sha256(root / "prepared_manifest.json")
            and summary["cases_completed"] == [case]
            and summary["all_attempted"] is True
            and summary["calibration_plan_sha256"] == plan["plan_sha256"],
            "terminal summary differs")
    result = historical.verify_row(root, row, source, image, data, hashes)
    cid = terminal_cid(row)
    sealed_path = folder / "terminal_evidence.json"
    sealed = execution.read(sealed_path)
    require(sealed["sealed"] is True and sealed["source_hashes"] == row["result"]["source_hashes"],
            "terminal evidence source hashes differ")
    record = {"case": case, "parent": entry["parent_id"], "tool": tool,
              "source_commit": source, "image": image, "cid": cid,
              "candidate_sha256": hashes, "candidate_manifest_sha256": entry["candidate_manifest_sha256"],
              "plan_sha256": plan["plan_sha256"], "depth": entry["background_target_x"],
              "case_sha256": sha256(folder / "case.json"),
              "terminal_sha256": sha256(sealed_path), "evidence_root": str(folder.resolve())}
    if tool in rivals.PX_TOOLS:
        contract = rivals.verify_attested_identity(tool,image,source,digest=campaign["receipt_sha256"])
        record["px_identity"] = rivals.px_witness_identity(contract)
    if result["status"] != "success":
        return {**record, "status": "failed", "error": result.get("error")}
    require(sha256(timer) == PINS["inside_container_timing.py"], "timer pin differs")
    args = result["argv"]
    profile = campaign["parallel_contract"]["profile"]
    expected_args = build_command(data / case, folder, image, timer,
                                  result["container_name"], args[args.index("--cidfile")+1],
                                  threads=profile["threads"])
    require(args == expected_args, "actual assembly command differs from pinned integrated invocation")
    require(result["exit_code"] == 0 and result["returncode"] == 0, "successful result has nonzero exit")
    verify_successful_outputs(folder, sealed["metrics"]["outputs"])
    manifest = execution.read(data / case / "manifest.json")
    rescore = evaluate(folder, manifest=manifest, truth_path=data / case / execution.TRUTH)
    require(rescore == result["uncovered_alignment"] and result["score"] == rescore["covered"]["score"],
            "independent paired alignment differs")
    score = rescore["covered"]["score"]
    require(type(score) in (int, float) and math.isfinite(score) and 0 <= score <= 10000,
            "invalid normalized covered score")
    admission = assess(folder, data / case / execution.TRUTH,
                       expected_output=rescore["covered"]["output_sha256"],
                       expected_truth=hashes[execution.TRUTH])
    return {**record, "status": "verified", "covered": score,
            "uncovered": rescore["uncovered"]["score"],
            "per_truth": rescore["covered"]["per_truth"],
            "covered_output_sha256": rescore["covered"]["output_sha256"],
            "admission": admission, "meets_admission": admission["pass"]}


def collect(root, *, campaign_sha, plan_path, plan_sha, parent_root, tool, source, image, receipt_sha):
    root = Path(root).resolve()
    require(sha256(root/"campaign.json") == campaign_sha, "campaign digest differs")
    campaign = execution.read(root/"campaign.json")
    selected = campaign_identity(campaign, tool=tool, source=source, image=image,
                                 plan_sha=plan_sha, receipt_sha=receipt_sha)
    from . import fresh_seed_experiment
    plan_doc = execution.read(plan_path)
    require(sha256(plan_path) == plan_sha, "readback plan digest differs")
    require(plan_doc["schema"] in (execution.SCHEMA, fresh_seed_experiment.SCHEMA,
                                   rival_ram_remeasure.SCHEMA), "unknown readback plan schema")
    experiment = plan_doc["schema"] == fresh_seed_experiment.SCHEMA
    records, pending, deferred = [], [], []
    for case in selected:
        home = root / case
        if not home.is_dir():
            pending.append(case)
            continue
        plan = execution.load_plan(plan_path, plan_sha, parent_root, [case])
        observed = []
        for attempt in [home, *sorted(home.glob("retry-*"))]:
            require(not attempt.is_symlink(), "symlink attempt root")
            row = verify_attempt(attempt, campaign, case, plan, tool=tool)
            if row is None:
                continue
            if row["status"] == "deferred":
                deferred.append(row)
            else:
                observed.append(row)
        require(len(observed) <= 1, "duplicate measured case; do not choose the best")
        if observed:
            records.extend(observed)
        else:
            pending.append(case)
    return {"schema": fresh_seed_experiment.READBACK_SCHEMA if experiment else SCHEMA,
            "campaign_sha256": campaign_sha, "tool": tool,
            "plan_sha256": plan_sha, "records": records, "pending": pending,
            "deferred": deferred, "verified": sum(r["status"] == "verified" for r in records),
            "witnessed": sum(r.get("meets_admission", False) for r in records),
            "cohort_qualified": False}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--campaign", type=Path, required=True)
    p.add_argument("--campaign-sha256", required=True)
    p.add_argument("--plan", type=Path, required=True)
    p.add_argument("--plan-sha256", required=True)
    p.add_argument("--parent", type=Path, default=Path(DEFAULT_DATA))
    p.add_argument("--tool", choices=("ivanka",*rivals.RIVALS), required=True)
    p.add_argument("--source", required=True)
    p.add_argument("--image", required=True)
    p.add_argument("--receipt-sha256", required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    report = collect(a.campaign, campaign_sha=a.campaign_sha256, plan_path=a.plan,
                     plan_sha=a.plan_sha256, parent_root=a.parent, tool=a.tool,
                     source=a.source, image=a.image, receipt_sha=a.receipt_sha256)
    with a.out.open("x") as f:
        json.dump(report, f, indent=2, sort_keys=True)
        f.write("\n")
    print("CALIBRATION_READBACK", a.tool, report["verified"], report["witnessed"],
          "pending", len(report["pending"]), flush=True)


if __name__ == "__main__":
    main()
