"""Read back completed development overlays without admitting them to any gate."""
import argparse
import json
from pathlib import Path

from benchmarks.fail_closed_guard import lease, teardown
from benchmarks.weighted_alignment import covered_arm
from .gate_metrics import successful
from . import p1_development_overlay as d


def read(path):
    return json.loads(d.regular_path(path).read_bytes())


def validate_lease(events, guard, proof, owner):
    ident = guard["lease"]
    cid = proof["cid"]
    owned = [e for e in events if e.get("lease") == ident]
    d.require(guard["status"] == "completed" and guard["stop_retired_by"] == owner
              and any(e.get("state") == "active" and e.get("cid") == cid
                      and e.get("owner") == owner for e in owned),
              "guard did not bind this exact diagnostic")
    terminal = lease.latest(owned).get(ident, {})
    d.require(terminal.get("state") == "released"
              and terminal.get("cid") == cid and terminal.get("owner") == owner,
              "exact diagnostic lease not released")
    closure = guard["result"]["teardown"]
    teardown.require_proof(closure, cid)
    d.require(any(e.get("event") == "stop_retired" and e.get("proof") == closure
                  and e.get("owner") == owner and e.get("cid") == cid for e in owned),
              "diagnostic teardown differs from journal")


def verify(plan_path, pin, *, include_hybrid=False):
    plan_path = d.regular_path(plan_path)
    d.require(d.r.sha256(plan_path) == pin, "plan hash differs")
    plan = read(plan_path)
    d.require(d.valid_fields(plan) and plan["schema"] == d.SCHEMA
              and plan["base_image"] == d.r.PARENT_IMAGE, "invalid plan")
    root = Path(plan["evidence_root"])
    d.require(root.is_absolute() and root.resolve() == root, "invalid evidence root")
    prepared_path = root/"prepared.json"
    prepared, result, proof = (read(root/x) for x in
                               ("prepared.json", "diagnostic.json", "mount-proof.json"))
    for record in (prepared, result):
        d.require(record["schema"] == d.RESULT and record["development_only"] is True
                  and record["qualification_claim"] is False and record["plan_sha256"] == pin,
                  "not an isolated development diagnostic")
    d.require(prepared["plan"] == plan and result["prepared_sha256"] == d.r.sha256(prepared_path)
              and result["mount_proof_sha256"] == d.r.sha256(root/"mount-proof.json")
              and result["status"] == "success" and result["returncode"] == 0
              and result["truth_used_at_assembly_time"] is False, "diagnostic receipt differs")
    for field in ("case", "base_image", "source_commit", "artifact_sha256"):
        d.require(result[field] == plan[field], "result identity differs")
    d.require(proof["artifact_sha256"] == plan["artifact_sha256"]
              and proof["base_image"] == plan["base_image"], "mount proof differs")
    d.check_artifact(plan["artifact_path"], plan["artifact_sha256"])
    data, frozen, timer = map(Path, (d.r.DEFAULT_DATA, d.r.DEFAULT_FROZEN, d.r.DEFAULT_TIMER))
    d.r.verify_pins(data, frozen, timer)
    case, hashes, manifest_sha, calibration = d.case_binding(plan, data, frozen)
    d.require(prepared["case_hashes"] == hashes
              and prepared["input_sha256"] == d.r.input_fingerprint(hashes)
              and prepared["manifest_sha256"] == manifest_sha
              and prepared.get("calibration") == calibration,
              "canonical input differs")
    argv = read(root/"argv.json")
    expected = d.command(plan, case, root/"outputs", timer,
                         argv[argv.index("--name")+1], argv[argv.index("--cidfile")+1],
                         prepared["operator_bindings"]["parallel_contract"]["profile"]["threads"])
    d.require(argv == expected, "diagnostic command differs")
    expected_mounts = {}
    for i, arg in enumerate(argv):
        if arg == "-v":
            src, dest, mode = argv[i+1].split(":")
            expected_mounts[dest] = [src, mode == "rw"]
    d.require(proof["mounts"] == expected_mounts, "mount evidence differs")
    boundary = prepared["shared_px_boundary"]
    d.require(boundary["lease_root"] == d.r.SHARED_PX_BOUNDARY["lease_root"]
              and boundary["shared"] is True, "not shared guard evidence")
    validate_lease(lease.events(boundary["lease_root"]), result["guard"], proof, plan["owner"])
    expected_outputs = {"conseq.csv", "conseq_all.csv", "timing.json", "podman.log"}
    from benchmarks.retention_policy import UNSTITCHED_SCORING, RAW_ASSEMBLY_FILES
    observed=set(result["output_sha256"])
    d.require((observed-UNSTITCHED_SCORING-RAW_ASSEMBLY_FILES) in (expected_outputs,
                 expected_outputs | {"nuc.csv", "insertions.csv"}), "output evidence differs")
    for name, digest in result["output_sha256"].items():
        d.require(d.r.sha256(d.regular_path(root/"outputs"/name)) == digest,
                  "output hash differs: " + name)
    measured = d.r.score_case(case, root/"outputs", {}, plan["base_image"])
    for field in ("score", "per_truth", "final_dominant", "uncovered_alignment", "timing"):
        d.require(result[field] == measured[field], "independent score differs: " + field)
    rivals = []
    frozen_row = None
    if calibration is None:
        known = {x["id"]: x["sha256"] for x in read(data/"cohort.json")["cases"]}
        rows, _ = d.r.load_frozen(frozen, d.r.PINS["phase-synthetic464/results.jsonl"], known)
        frozen_row = rows[plan["case"]]
        rivals = [arm["score"] for name, raw in frozen_row["results"].items()
                  if name != "ivanka" and successful(arm := covered_arm(raw, "synthetic"))]
    report = {"schema": "ivanka.p1.development-readback.v1", "qualification_claim": False,
            "case": plan["case"], "source_commit": plan["source_commit"],
            "artifact_sha256": plan["artifact_sha256"], "plan_sha256": pin,
            "diagnostic_sha256": d.r.sha256(root/"diagnostic.json"),
            "cid": proof["cid"], "score": measured["score"],
            "best_frozen_rival": max(rivals, default=None),
            "ratio_to_best_rival": measured["score"]/max(rivals) if rivals and max(rivals)>0 else None,
            "guard": result["guard"], "output_sha256": result["output_sha256"]}
    if calibration is not None:
        report["calibration"] = calibration
    if include_hybrid:
        from .p1_development_hybrid import project
        return report, project(report, case, root/"outputs", manifest_sha,
                               prepared["input_sha256"], plan["base_image"],
                               result, frozen_row)
    return report


def verify_hybrid(plan_path, pin):
    """Independent post-retention projection with the unchanged v1 receipt."""
    return verify(plan_path, pin, include_hybrid=True)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--plan", required=True)
    p.add_argument("--plan-sha256", required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--hybrid-out", type=Path)
    a = p.parse_args(argv)
    if a.hybrid_out is None:
        result = verify(a.plan, a.plan_sha256)
    else:
        result, hybrid = verify(a.plan, a.plan_sha256, include_hybrid=True)
        with a.hybrid_out.open("x") as stream:
            json.dump(hybrid, stream, indent=2, sort_keys=True)
            stream.write("\n")
    with a.out.open("x") as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
        stream.write("\n")
    if a.hybrid_out is not None:
        print(hybrid["case"], hybrid["score"], hybrid["ratio_to_best_rival"], hybrid["score_origin"])
    else:
        print(result["case"], result["score"], result["ratio_to_best_rival"], "historical_final_MAX")


if __name__ == "__main__":
    main()
