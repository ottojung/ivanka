"""Choose unmeasured, independently witnessed original inputs first.

Historical scores determine scheduling only. They never stand in for a new
candidate measurement or certify the partial cohort.
"""
import argparse
import json
from pathlib import Path
from collections import Counter

from benchmarks.weighted_alignment import covered_arm
from .gate import BASELINES
from .gate_metrics import successful
from .p1_admission import AdmissionRegistry
from .p1_full464_controller import PINS, load_frozen, sha256


def rank(frozen, measured, registry):
    if set(measured) - set(frozen) or set(registry.cases) != set(frozen):
        raise ValueError("case roster differs")
    rows = []
    for case, row in frozen.items():
        if case in measured:
            if measured[case]["input_sha256"] != row["input_sha256"]:
                raise ValueError("measured case input differs")
            continue
        witnesses = registry.witness(row)
        if not witnesses:
            continue
        arms = {tool: covered_arm(arm, "synthetic")
                for tool, arm in row["results"].items()}
        old = arms.get("ivanka")
        rival_scores = [arms[t]["score"] for t in BASELINES if successful(arms.get(t))]
        best = max(rival_scores, default=None)
        old_score = old["score"] if successful(old) else None
        # Unknown historical arms need measurement too, but are not called losses.
        deficit = max(0, .9*best-old_score) if best is not None and old_score is not None else None
        loss = max(0, best-old_score) if best is not None and old_score is not None else None
        rows.append({"case": case, "family": row["family"], "input_sha256": row["input_sha256"],
                     "original_witnesses": witnesses, "historical_ivanka_score": old_score,
                     "historical_best_rival": best, "historical_floor_deficit": deficit,
                     "historical_pair_loss": loss, "historical_rival_count": len(rival_scores)})
    return sorted(rows,key=lambda r:(r["historical_floor_deficit"] is None,
                  -(r["historical_floor_deficit"] or 0),-(r["historical_pair_loss"] or 0),
                  -r["historical_rival_count"],r["case"]))


def read(path, expected):
    if path.is_symlink() or sha256(path) != expected:
        raise ValueError("scheduling source digest differs")
    return path.read_text()


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("cohort","frozen","matrix","summary","registry","out"):
        p.add_argument("--"+key,type=Path,required=True)
    for key in ("matrix","summary","registry"):
        p.add_argument("--"+key+"-sha256",required=True)
    a=p.parse_args(argv)
    c=json.loads(read(a.cohort,PINS["cohort.json"]))
    known={r["id"]:r["sha256"] for r in c["cases"]}
    if len(known)!=464 or len(c["cases"])!=464:
        raise ValueError("canonical roster differs")
    frozen,frozen_sha=load_frozen(a.frozen,PINS["phase-synthetic464/results.jsonl"],known)
    summary=json.loads(read(a.summary,a.summary_sha256))
    records=[json.loads(s) for s in read(a.matrix,a.matrix_sha256).splitlines() if s.strip()]
    measured={r["id"]:r for r in records}
    if (summary["schema"]!="ivanka.p1.guarded-synthetic-readback.v1"
            or summary["alignment_revision"]!="covered_unweighted_p1_v1"
            or summary["cohort_sha256"]!=PINS["cohort.json"]
            or summary["frozen_results_sha256"]!=frozen_sha
            or len(measured)!=len(records) or summary["attempted"]!=len(records)
            or set(summary["remaining"])!=set(known)-set(measured)):
        raise ValueError("current readback differs")
    for r in records:
        provenance=r["provenance"]
        if (provenance["candidate_image"]!=summary["candidate_image"]
                or provenance["candidate_source_commit"]!=summary["candidate_source_commit"]
                or provenance["frozen_results_sha256"]!=frozen_sha):
            raise ValueError("mixed candidate identity")
    registry=AdmissionRegistry(a.registry,a.registry_sha256)
    if registry.cohort!=PINS["cohort.json"]:
        raise ValueError("admission cohort differs")
    rows=rank(frozen,measured,registry)
    out={"schema":"ivanka.p1.original-order.v1","qualification_claim":False,
         "candidate_image":summary["candidate_image"],
         "candidate_source_commit":summary["candidate_source_commit"],
         "cohort_sha256":PINS["cohort.json"],"frozen_results_sha256":frozen_sha,
         "matrix_sha256":a.matrix_sha256,"summary_sha256":a.summary_sha256,
         "registry_sha256":a.registry_sha256,"ordered_cases":[r["case"] for r in rows],
         "families":dict(Counter(r["family"] for r in rows)),"rows":rows}
    with a.out.open("x") as f:
        json.dump(out,f,sort_keys=True,indent=2);f.write("\n")
    print("P1_ORIGINAL_ORDER",len(rows),out["ordered_cases"][:12])


if __name__=="__main__":
    main()
