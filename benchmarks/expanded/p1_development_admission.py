"""Read-only admission diagnostics for retained calibration overlays.

These are not canonical admission witnesses or qualification receipts.
"""
import argparse
import json
from pathlib import Path

from . import p1_admission as admission
from . import p1_development_overlay as d
from . import p1_development_readback as readback

SCHEMA = "ivanka.p1.development-admission-diagnostic.v1"
TRUTH = "hidden-truth/haplotypes.fasta"


def verify(plan_path, pin):
    legacy, hybrid = readback.verify_hybrid(plan_path, pin)
    plan_path = d.regular_path(plan_path)
    d.require(d.r.sha256(plan_path) == pin, "plan hash differs")
    plan = readback.read(plan_path)
    d.require(d.r.sha256(plan_path) == pin, "plan changed during read")
    for field in ("case", "source_commit", "artifact_sha256"):
        d.require(plan[field] == legacy[field] == hybrid[field],
                  "admission diagnostic identity differs")
    d.require(legacy["qualification_claim"] is False
              and hybrid["qualification_claim"] is False
              and legacy["plan_sha256"] == hybrid["plan_sha256"] == pin
              and legacy["diagnostic_sha256"] == hybrid["diagnostic_sha256"]
              and hybrid["execution_status"] == "success",
              "not a verified development result")
    cal = legacy.get("calibration")
    d.require(cal is not None, "calibration overlay required")
    case = legacy["case"]
    entry = cal["cases"][case]
    truth = entry["candidate_sha256"][TRUTH]
    covered = legacy["output_sha256"]["conseq.csv"]
    d.require(cal["plan_sha256"] == plan["calibration_plan_sha256"]
              and entry["candidate_manifest_sha256"] == hybrid["manifest_sha256"]
              and truth == hybrid["truth_sha256"]
              and covered == hybrid["covered_sha256"],
              "admission diagnostic input or output differs")
    assessment = admission.assess(
        Path(plan["evidence_root"])/"outputs",
        Path(cal["candidate_root"])/case/TRUTH,
        expected_output=covered, expected_truth=truth)
    return {"schema": SCHEMA, "qualification_claim": False,
            "canonical_admission_witness": False, "case": case,
            "parent_id": entry["parent_id"], "plan_sha256": pin,
            "source_commit": legacy["source_commit"],
            "artifact_sha256": legacy["artifact_sha256"],
            "diagnostic_sha256": legacy["diagnostic_sha256"],
            "calibration_plan_sha256": cal["plan_sha256"],
            "input_sha256": hybrid["input_sha256"],
            "manifest_sha256": hybrid["manifest_sha256"],
            "alignment_status": hybrid["status"],
            "alignment_score": hybrid["score"],
            "score_origin": hybrid["score_origin"],
            "admission": assessment}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--plan", required=True)
    p.add_argument("--plan-sha256", required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args(argv)
    report = verify(args.plan, args.plan_sha256)
    with args.out.open("x") as stream:
        json.dump(report, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(report["case"], report["admission"]["pass"],
          "development diagnostic only")


if __name__ == "__main__":
    main()
