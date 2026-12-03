"""Explain admission deficits across retained stages; never confer admission.

Final output and truth are pinned by a verified readback. Intermediate
artifacts are diagnostic observations, not attested independent witnesses.
A missing intermediate is distinct from a present stage without a witness.
"""
import argparse
from collections import Counter
import csv
import io
import json
from pathlib import Path

from benchmarks.uncovered_consensus import ALPHABET, read_final
from .p1_admission import best_witness, digest
from .score import read_fasta
from .synthetic import fingerprint

SCHEMA = "ivanka.synthetic.admission-stage-diagnostics.v1"
STAGES = ("unstitched_contigs.csv", "stitched_contigs.csv",
          "contigs.csv", "remap_conseq.csv")


def stage(folder, name):
    p = folder / name
    if not p.exists():
        return None
    if p.is_symlink() or not p.is_file():
        raise ValueError("unsafe intermediate path")
    data = p.read_bytes()
    reader = csv.DictReader(io.StringIO(data.decode("utf8"), newline=""))
    field = "sequence" if name == "remap_conseq.csv" else "contig"
    if field not in (reader.fieldnames or []):
        raise ValueError("missing intermediate sequence field")
    seqs = []
    for row in reader:
        if None in row or row[field] is None:
            raise ValueError("malformed intermediate sequence row")
        seq = row[field].upper()
        if seq and set(seq) - ALPHABET:
            raise ValueError("invalid intermediate alphabet")
        if seq:
            seqs.append(seq)
    return {"sha256": digest(data), "sequences": seqs}


def classify(stages):
    """True is a single qualifying sequence, False is no such sequence."""
    if stages["covered"] is True:
        return "covered_witness"
    if stages["uncovered"] is True:
        return "covered_depth_deficit"
    if stages["stitched_contigs.csv"] is True and stages["contigs.csv"] is False:
        return "reference_stitching_deficit"
    if stages["unstitched_contigs.csv"] is True and stages["stitched_contigs.csv"] is False:
        return "pre_reference_stitching_deficit"
    if stages["contigs.csv"] is True:
        return "post_stitching_deficit"
    if stages["unstitched_contigs.csv"] is False:
        return "unstitched_deficit"
    return "unlocalized"


def inspect(folder, truth_path, *, truth_sha, covered_sha, uncovered_sha):
    if truth_path.is_symlink() or fingerprint(truth_path) != truth_sha:
        raise ValueError("diagnostic truth digest differs")
    stages = {name: stage(folder, name) for name in STAGES}
    stages["covered"] = read_final(folder, uncovered=False)
    stages["uncovered"] = read_final(folder, uncovered=True)
    if stages["covered"]["sha256"] != covered_sha or stages["uncovered"]["sha256"] != uncovered_sha:
        raise ValueError("diagnostic final digest differs")
    rows = []
    for i, truth in enumerate(read_fasta(truth_path)):
        observations = {name: None if s is None else best_witness(truth, s["sequences"])
                        for name, s in stages.items()}
        states = {name: None if s is None else observations[name] is not None
                  for name, s in stages.items()}
        rows.append({"truth_index": i, "length": len(truth), "states": states,
                     "classification": classify(states), "observations": observations})
    return {"truth_sha256": truth_sha, "stage_sha256": {
                name: None if s is None else s["sha256"] for name, s in stages.items()},
            "truths": rows, "qualification_claim": False,
            "intermediate_provenance": "retained_observation_only"}


def collect(readback, expected, plan_path, plan_sha):
    if fingerprint(readback) != expected or fingerprint(plan_path) != plan_sha:
        raise ValueError("diagnostic source pin differs")
    doc = json.loads(readback.read_text())
    plan = json.loads(plan_path.read_text())
    if doc["schema"] != "ivanka.synthetic.calibration-readback.v1" or doc["plan_sha256"] != plan_sha:
        raise ValueError("unexpected diagnostic readback")
    entries = {r["case_id"]: r for r in plan["cases"]}
    root = Path(plan["candidate_root"])
    reports = []
    for r in doc["records"]:
        if r["status"] != "verified":
            continue
        entry = entries[r["case"]]
        if entry["candidate_sha256"] != r["candidate_sha256"]:
            raise ValueError("diagnostic input identity differs")
        folder = Path(r["evidence_root"])
        terminal = folder / "terminal_evidence.json"
        if fingerprint(terminal) != r["terminal_sha256"]:
            raise ValueError("diagnostic terminal digest differs")
        outputs = json.loads(terminal.read_text())["metrics"]["outputs"]
        result = inspect(folder, root/r["case"]/"hidden-truth/haplotypes.fasta",
                         truth_sha=r["candidate_sha256"]["hidden-truth/haplotypes.fasta"],
                         covered_sha=r["covered_output_sha256"],
                         uncovered_sha=outputs["conseq_all.csv"]["sha256"])
        reports.append({"case": r["case"], "terminal_sha256": r["terminal_sha256"], **result})
    return {"schema": SCHEMA, "qualification_claim": False, "readback_sha256": expected,
            "plan_sha256": plan_sha, "cases": reports,
            "counts": dict(Counter(t["classification"] for r in reports for t in r["truths"]))}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("readback", "plan", "out"):
        p.add_argument("--"+name, type=Path, required=True)
    for name in ("readback-sha256", "plan-sha256"):
        p.add_argument("--"+name, required=True)
    a = p.parse_args()
    report = collect(a.readback, a.readback_sha256, a.plan, a.plan_sha256)
    with a.out.open("x") as f:
        json.dump(report, f, sort_keys=True, indent=2)
        f.write("\n")
    print(report["counts"])


if __name__ == "__main__":
    main()
