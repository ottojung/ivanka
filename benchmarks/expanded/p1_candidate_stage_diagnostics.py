"""Localize truth-witness loss in verified original-input P1 attempts.

This is a read-only diagnostic. Intermediate artifacts are observations,
not independent admission receipts. It never changes a gate or candidate.
"""
import argparse
from collections import Counter
import json
from pathlib import Path

from . import p1_synthetic_readback as readback
from .admission_stage_diagnostics import inspect
from .p1_full464_controller import DEFAULT_DATA, DEFAULT_FROZEN, sha256

SCHEMA = "ivanka.p1.guarded-stage-diagnostics.v1"


def sealed_outputs(folder, candidate):
    """Bind both final stages to the sealed successful attempt."""
    terminal = folder/"terminal_evidence.json"
    pin = sha256(terminal)
    if ((folder/"terminal_evidence.json.sha256").read_text().strip() != pin
            or terminal.is_symlink()):
        raise ValueError("terminal evidence digest differs")
    doc = json.loads(terminal.read_text())
    if (doc["sealed"] is not True or doc["candidate"]["status"] != "success"
            or doc["candidate"]["source_hashes"] != candidate["source_hashes"]
            or doc["case_sha256"] != sha256(folder/"case.json")):
        raise ValueError("terminal evidence source differs")
    outputs = doc["metrics"]["outputs"]
    pair = candidate["uncovered_alignment"]
    from benchmarks.retention_policy import UNSTITCHED_SCORING, RAW_ASSEMBLY_FILES
    if (set(outputs)-UNSTITCHED_SCORING-RAW_ASSEMBLY_FILES-{"nuc.csv","insertions.csv"} != {"conseq.csv", "conseq_all.csv"}
            or outputs["conseq.csv"]["sha256"] != pair["covered"]["output_sha256"]
            or outputs["conseq_all.csv"]["sha256"] != pair["uncovered"]["output_sha256"]):
        raise ValueError("terminal evidence final output differs")
    return pin, outputs


def collect(batches, source, image, *, data=DEFAULT_DATA, frozen=DEFAULT_FROZEN):
    rows, summary = readback.collect(batches,source,image,data=data,frozen=frozen,evaluate=False)
    paths = {}
    for root in map(Path,batches):
        for line in (root/"results.jsonl").read_text().splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            name = row["case_id"]
            if name in paths:
                raise ValueError("duplicate diagnostic attempt")
            paths[name] = root/name
    cases, failed = [], []
    for row in rows:
        name = row["id"]
        candidate = row["results"]["ivanka"]
        if candidate["status"] != "success":
            failed.append({"case":name,"status":candidate["status"],"error":candidate.get("error")})
            continue
        folder = paths[name]
        pin, outputs = sealed_outputs(folder,candidate)
        report = inspect(folder,Path(data)/name/"hidden-truth/haplotypes.fasta",
            truth_sha=candidate["source_hashes"]["hidden-truth/haplotypes.fasta"],
            covered_sha=outputs["conseq.csv"]["sha256"],
            uncovered_sha=outputs["conseq_all.csv"]["sha256"])
        cases.append({"case":name,"terminal_sha256":pin,**report})
    return {"schema":SCHEMA,"qualification_claim":False,"admission_claim":False,
            "candidate_source_commit":source,"candidate_image":image,
            "cohort_sha256":summary["cohort_sha256"],"frozen_results_sha256":summary["frozen_results_sha256"],
            "attempted":summary["attempted"],"successful":summary["successful"],
            "prelaunch_refusals":summary["prelaunch_refusals"],"failed":failed,
            "counts":dict(Counter(t["classification"] for r in cases for t in r["truths"])),
            "cases":cases}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",required=True)
    p.add_argument("--image",required=True)
    p.add_argument("--batch",action="append",type=Path,required=True)
    p.add_argument("--data",default=DEFAULT_DATA)
    p.add_argument("--frozen",default=DEFAULT_FROZEN)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    report=collect(a.batch,a.source,a.image,data=a.data,frozen=a.frozen)
    with a.out.open("x") as f:
        json.dump(report,f,sort_keys=True,indent=2);f.write("\n")
    print("P1_GUARDED_STAGE_DIAGNOSTICS",report["attempted"],report["counts"])


if __name__=="__main__":
    main()
