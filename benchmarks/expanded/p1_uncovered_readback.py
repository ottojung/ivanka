"""Current P1 alignment, rescored from the same verified terminal executions.

The old reader remains the immutable covered-evidence verifier; this reader
makes a separate, explicitly versioned matrix using both candidate and rival
final uncovered outputs. No executions or original receipts are changed.
"""
import argparse
import json
from pathlib import Path

from benchmarks.uncovered_consensus import SYNTHETIC_ORIGIN
from benchmarks.uncovered_scoring import evaluate, primary_arm
from . import p1_synthetic_readback as historical
from .gate import summarize_gate
from .p1_full464_controller import sha256


def derive(arm, folder, manifest, truth):
    if arm.get("status") != "success":
        return dict(arm)
    try:
        rescore = evaluate(folder, manifest=manifest, truth_path=truth)
    except FileNotFoundError:
        return {**arm, "status": "alignment_unavailable",
                "execution_status": "success", "score": None,
                "score_origin": SYNTHETIC_ORIGIN,
                "covered_alignment_score": arm["score"],
                "verified_covered_arm": {k: arm[k] for k in
                    ("score", "score_origin", "per_truth", "final_dominant")},
                "alignment_unavailable": "missing_final_consensus"}
    if (rescore["covered"]["output_sha256"] != arm["final_dominant"]["conseq_csv_sha256"]):
        raise ValueError("covered output differs from original receipt")
    recorded = arm.get("uncovered_alignment")
    if recorded is not None and recorded != rescore:
        raise ValueError("prospectively sealed uncovered score differs")
    return {**primary_arm(arm, rescore),
            "uncovered_evidence_kind": ("execution_sealed" if recorded is not None
                                        else "retained_sibling_snapshot")}


def collect(batches, source, image, *, data=historical.DEFAULT_DATA,
            frozen=historical.DEFAULT_FROZEN, resources=None, admission_registry=None):
    data = Path(data)
    frozen = Path(frozen)
    records, old = historical.collect(batches, source, image, data=data,
                                      frozen=frozen, resources=resources, evaluate=False)
    roots = {}
    for root in map(Path, batches):
        for row in historical.read(root / "prepared_manifest.json")["explicit_case_list"]:
            folder = root / row
            if (folder / "case.json").is_file():
                receipt = historical.read(folder / "case.json")
                if receipt.get("guard", {}).get("status") == "completed":
                    if row in roots:
                        raise ValueError("duplicate completed candidate")
                    roots[row] = folder
    for row in records:
        name = row["id"]
        manifest = historical.read(data / name / "manifest.json")
        truth = data / name / manifest["hidden_truth_file"]
        for tool, arm in row["results"].items():
            if arm.get("status") != "success":
                continue
            if tool == "ivanka":
                folder = roots[name]
            else:
                # The historical reader already pinned results.jsonl and
                # exact case inputs. Also verify the on-disk arm receipt.
                folder = frozen.parent / name / tool
                raw = historical.read(folder / "execution.json")
                if any(raw.get(k) != arm.get(k) for k in
                       ("score", "score_origin", "sha256", "per_truth", "final_dominant")):
                    raise ValueError("rival execution differs from frozen matrix")
            row["results"][tool] = derive(arm, folder, manifest, truth)
            row["results"][tool]["rescore_source_receipt_sha256"] = sha256(
                folder / ("case.json" if tool == "ivanka" else "execution.json"))
    summary = {**old, "schema": "ivanka.p1.uncovered-synthetic-readback.v1",
               "alignment_revision": "uncovered", "score_origin": SYNTHETIC_ORIGIN,
               "sample_progress": historical.sample_progress(records, resources,project=False)}
    if not old["remaining"]:
        summary["synthetic_gate"] = summarize_gate(records, resources=resources,
                                                    cohorts=("synthetic",), admission_registry=admission_registry)
    return records, summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True)
    parser.add_argument("--image", required=True)
    parser.add_argument("--batch", action="append", required=True)
    parser.add_argument("--data", default=historical.DEFAULT_DATA)
    parser.add_argument("--frozen", default=historical.DEFAULT_FROZEN)
    parser.add_argument("--resources", default=historical.DEFAULT_RESOURCES)
    parser.add_argument("--admission-registry", type=Path)
    parser.add_argument("--admission-registry-sha256")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    from assembler_bench.resource_peak import load
    from .p1_admission import AdmissionRegistry
    admission = AdmissionRegistry.optional(args.admission_registry, args.admission_registry_sha256)
    records, summary = collect(args.batch, args.source, args.image, data=args.data,
                               frozen=args.frozen, resources=load(Path(args.resources)), admission_registry=admission)
    args.out.mkdir(parents=True, exist_ok=False)
    with (args.out / "matrix.jsonl").open("x") as f:
        for row in records:
            f.write(json.dumps(row, sort_keys=True) + "\n")
    (args.out / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print("P1_UNCOVERED_READBACK", summary["attempted"], summary["sample_progress"]["counts"], flush=True)


if __name__ == "__main__":
    main()
