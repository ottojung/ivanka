"""Read-only diagnostic: compare guarded current P0 results with an archived variant.

Use identical inputs, the same frozen rival matrix, one shared unmapped weight
and one common scale across both candidates. A partial comparison cannot
promote an assembler or qualify P0. No sample names or sequences are emitted.
"""
import argparse
import hashlib
import json
from pathlib import Path

from benchmarks.p2_archived_physical import bound_archive
from benchmarks.p2_physical_pareto import load_records, read_fingerprint
from benchmarks.psi_acceptance import summarize
from benchmarks.weighted_alignment import (
    WeightRegistry, covered_arm, covered_scores, row_weight, sample_scale,
    weighted_difference,
)
from .p0_physical_evidence import (
    ROSTER, campaign_batches, identity_failure_retry_plan, join, recover_identity_failures,
    read_json,
)
from .p1_full464_controller import sha256
from .p1_physical_score import score_final_max
from .gate_metrics import successful

SCHEMA = "ivanka.p0.paired-archive-diagnostic.v1"


def pinned(path, pin):
    path = Path(path)
    if path.resolve() != path or not path.is_file() or sha256(path) != pin:
        raise ValueError("archive source pin differs")
    return path


def archive_index(archive, plan_pin, frozen, ledger_pin, witness_pin):
    plan = read_json(pinned(archive/"frozen-physical-plan.json",plan_pin))
    if (plan["original_comparator_reruns"] != 0
            or plan["original_terminal_results_overwritten"] is not False):
        raise ValueError("archive is not frozen-rival evidence")
    pinned(frozen/"minimal-images.json",plan["frozen_manifest_sha256"])
    ledger = pinned(frozen/"phase-real198/ivanka/results.jsonl",ledger_pin)
    witness = read_json(pinned(frozen/"physical-input-pairs-witness.json",witness_pin))["samples"]
    originals = load_records(ledger)
    entries = {r["sample_sha256"]:r for r in plan["cases"]}
    if len(entries) != 198 or len(plan["cases"]) != 198 or set(originals) != set(witness):
        raise ValueError("archive roster differs")
    by_input = {}
    for name, row in originals.items():
        key = hashlib.sha256(name.encode()).hexdigest()
        fingerprint = read_fingerprint(witness[name])
        if fingerprint in by_input or key not in entries:
            raise ValueError("duplicate or missing archive input")
        by_input[fingerprint] = (row,witness[name],entries[key],key)
    if len(by_input) != 198:
        raise ValueError("archive input roster differs")
    return plan, by_input


def compare_one(row, old):
    """Both candidates already independently authenticated."""
    if old["read_fingerprint"] != row["input_sha256"]:
        raise ValueError("paired candidate input differs")
    arms = {k:covered_arm(v,"real") for k,v in row["results"].items()}
    candidate = arms["ivanka"]
    if not successful(candidate):
        return {"id":row["id"],"status":"current_not_success"}
    minimum, weighted = row_weight(arms,row["input_sha256"])
    if minimum is None or "ivanka" not in weighted:
        return {"id":row["id"],"status":"shared_weight_unavailable"}
    covered = covered_scores(arms)
    first, second = candidate["score"],old["score"]
    # Crucial: normalize the TWO candidate versions together, not with
    # independently chosen denominators from different qualification reports.
    scale = sample_scale({**covered,"archived_ivanka":second})
    delta = weighted_difference(first,second,minimum,scale)
    return {"id":row["id"],"status":"paired","current_covered":first,
            "archived_covered":second,"shared_minimum_unmapped_fraction":minimum,
            "common_scale":scale,"delta":delta,
            "final_bytes_equal":candidate["output_sha256"]["conseq.csv"] == old["conseq_sha256"]}


def compare(rows, archive, plan, by_input, frozen, *, scorer=score_final_max):
    if not rows or len(rows) != len({r["id"] for r in rows}) or not {r["id"] for r in rows} <= ROSTER:
        raise ValueError("invalid current diagnostic roster")
    results = []
    for row in rows:
        original,witness,entry,key = by_input[row["input_sha256"]]
        folder = archive/"physical-cases"/key
        if folder.resolve()!=folder:
            raise ValueError("unsafe archived case")
        checkpoint = frozen/"phase-real198/ivanka/checkpoints"/(key+".json")
        old = bound_archive(folder,entry,original,witness,plan,checkpoint)
        if scorer(folder) != (old["score"],old["conseq_sha256"]):
            raise ValueError("archived covered readback differs")
        results.append(compare_one(row,old))
    pairs = [r["delta"] for r in results if r["status"]=="paired"]
    return {"schema":SCHEMA,"observed":len(rows),"paired":len(pairs),
            "wins":sum(d>0 for d in pairs),"losses":sum(d<0 for d in pairs),
            "ties":sum(d==0 for d in pairs),
            "psi":summarize(pairs,interval_certificate=True) if pairs else None,
            "cohort_complete":len(rows)==198 and len(pairs)==198,
            "qualification_claim":False,"rows":results}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("archive","frozen","baseline","weight-registry","out"):
        p.add_argument("--"+name,type=Path,required=True)
    for name in ("archive-plan-sha256","original-ledger-sha256","input-witness-sha256",
                 "baseline-sha256","weight-registry-sha256","image","commit"):
        p.add_argument("--"+name,required=True)
    p.add_argument("--batch",action="append",default=[],type=Path)
    p.add_argument("--campaign",action="append",default=[],nargs=2,metavar=("ROOT","SHA256"))
    p.add_argument("--identity-retry",action="append",default=[],nargs=2,metavar=("BATCH","RESULTS_SHA256"))
    a=p.parse_args()
    batches=list(a.batch)
    for root,pin in a.campaign:
        batches.extend(campaign_batches(Path(root),pin,a.image,a.commit))
    current=join(a.baseline,a.baseline_sha256,batches,a.image,a.commit)
    retries=identity_failure_retry_plan(batches,a.image,a.commit)
    current,recovered=recover_identity_failures(current,retries,a.identity_retry,a.image,a.commit)
    registry=WeightRegistry(a.weight_registry,a.weight_registry_sha256)
    current=registry.attach_rows(current)
    plan,index=archive_index(a.archive,a.archive_plan_sha256,a.frozen,
                             a.original_ledger_sha256,a.input_witness_sha256)
    report=compare(current,a.archive,plan,index,a.frozen)
    report.update(current_image=a.image,current_commit=a.commit,
                  archived_image=plan["candidate_image_id"],archived_commit=plan["candidate_rust_commit"],
                  archive_plan_sha256=a.archive_plan_sha256,baseline_sha256=a.baseline_sha256,
                  weight_registry_sha256=a.weight_registry_sha256,
                  identity_failure_recoveries=recovered)
    with a.out.open("x") as f:
        json.dump(report,f,indent=2,sort_keys=True);f.write("\n")
    print("P0_PAIRED_DIAGNOSTIC",report["paired"],"wins",report["wins"],
          "losses",report["losses"],"ties",report["ties"])


if __name__=="__main__":
    main()
