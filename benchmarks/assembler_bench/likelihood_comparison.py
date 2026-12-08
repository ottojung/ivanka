"""Descriptive paired comparisons on verified signed likelihood evidence.

No imputation, new assembly execution, reference-free composite, or
qualification. Compare rankings only on the same case, stage and original
pair sample. Partial, nonrandom measurement coverage limits interpretation.
"""
import argparse
from collections import defaultdict
from itertools import combinations
import json
import math
from pathlib import Path
import statistics
import tempfile

from . import abundance_likelihood as fitted
from . import branch_data
from . import exact_likelihood as fixed

SCHEMA = "ivanka.paired-likelihood-comparison.v1"
TOLERANCE = 1e-8
RIVALS = ("iva", "abyss", "haploflow", "megahit", "spades", "velvet")
COHORTS = ("real", "synthetic")
METRICS = ("seeded", "fixed", "uniform", "fitted", "held_out", "alignment")
ORDERS = (("seeded", "fixed"), ("fixed", "fitted"), ("fixed", "held_out"),
          ("fitted", "held_out"), ("alignment", "fixed"), ("alignment", "held_out"))
DIFFERENCES = (("seeded", "fixed"), ("uniform", "fitted"),
               ("held_out", "fitted"))
ALIGNMENT_REVISIONS = frozenset(("uncovered_whole_seed_max_v1",
                                 "hybrid_raw_multitruth_final_v1"))
OUTCOMES = ("same", "reversed", "left_tie", "right_tie", "both_tied",
            "incompatible_input")


def number(x):
    return type(x) in (int, float) and math.isfinite(x)


def stats(values):
    return {"n":len(values), "mean":math.fsum(values)/len(values) if values else None,
            "median":statistics.median(values) if values else None,
            "min":min(values,default=None), "max":max(values,default=None)}


def sign(x):
    return 1 if x>TOLERANCE else -1 if x< -TOLERANCE else 0


def advantage(a,b,key,*,higher=("alignment",)):
    """Positive always means the first assembler has the better score."""
    return a[key]-b[key] if key in higher else b[key]-a[key]


def same_sample(a,b):
    return a["sample"]==b["sample"]


def stages(report):
    """One canonical case per cohort/stage; validate both proof families."""
    fixed.validate_report(report)
    fitted.validate_report(report)
    seen=set()
    result={c:{s:{} for s in fixed.STAGES} for c in COHORTS}
    for run in report["runs"]:
        cohort=run["cohort"]
        if cohort not in result or run.get("archive"):
            continue
        for row in run["samples"]:
            alias=row["alias"]
            for stage in fixed.STAGES:
                arms={}
                for tool in run["tools"]:
                    base=fixed.base_proof(row,tool)
                    if base is None:
                        continue
                    fixed.row_identity(run,row,tool,base)
                    if base["stages"][stage]["status"]!="measured":
                        continue
                    token=(cohort,alias,stage,tool)
                    fixed.require(token not in seen,"duplicate comparison observation")
                    seen.add(token)
                    binding=fixed.stage_binding(base,stage)
                    # The original input digests are not exposed by this audit.
                    sample=fixed.digest({"reads":binding["source"]["reads"],
                                         "sampling":binding["sampling"],
                                         "config":binding["config"]})
                    a={"sample":sample}
                    seeded=base["stages"][stage]["values"]["seeded_mean_pair_nll_upper_bound"]
                    if number(seeded):
                        a["seeded"]=seeded
                    p=row.get(fixed.KEY,{}).get(tool,{}).get(stage)
                    q=row.get(fitted.KEY,{}).get(tool,{}).get(stage)
                    if p is not None and p["status"]=="measured":
                        a["fixed"]=p["value"]
                    if q is not None:
                        if number(q["uniform_nll"]):
                            a["uniform"]=q["uniform_nll"]
                        if q["status"]=="measured":
                            a["fitted"]=q["fit_nll"]
                            if number(q["held_out_nll"]):
                                a["held_out"]=q["held_out_nll"]
                    # On physical inputs only, both stages are final MiCall
                    # alignment to the fixed reference panel, not known truth.
                    if cohort=="real" and run.get("alignment_revision") in ALIGNMENT_REVISIONS:
                        alignment=(row.get("score",{}).get(tool) if stage=="uncovered"
                                   else row.get("diagnostics",{}).get(tool,{}).get("covered_alignment_score"))
                        if number(alignment):
                            a["alignment"]=alignment
                    arms[tool]=a
                if arms:
                    fixed.require(alias not in result[cohort][stage],"duplicate comparison case")
                    result[cohort][stage][alias]=arms
    return result


def compare_orders(cases,left,right,*,higher=("alignment",)):
    counts=dict.fromkeys(OUTCOMES,0)
    eligible_cases=set()
    comparable_cases=set()
    reversed_cases=set()
    by_rival={r:dict.fromkeys(OUTCOMES,0) for r in RIVALS}
    by_case=defaultdict(lambda:dict.fromkeys(OUTCOMES[:-1],0))
    for alias,arms in cases.items():
        complete=[(t,a) for t,a in sorted(arms.items()) if left in a and right in a]
        for (ta,a),(tb,b) in combinations(complete,2):
            eligible_cases.add(alias)
            if not same_sample(a,b):
                outcome="incompatible_input"
            else:
                comparable_cases.add(alias)
                sa,sb=sign(advantage(a,b,left,higher=higher)),sign(advantage(a,b,right,higher=higher))
                if sa==sb==0:
                    outcome="both_tied"
                elif sa==0:
                    outcome="left_tie"
                elif sb==0:
                    outcome="right_tie"
                elif sa==sb:
                    outcome="same"
                else:
                    outcome="reversed"
                    reversed_cases.add(alias)
            counts[outcome]+=1
            if outcome!="incompatible_input":
                by_case[alias][outcome]+=1
            rival=tb if ta=="ivanka" else ta if tb=="ivanka" else None
            if rival in by_rival:
                by_rival[rival][outcome]+=1
    return {"eligible_cases":len(eligible_cases), "comparable_cases":len(comparable_cases),
            "reversed_cases":len(reversed_cases), "outcomes":counts,
            "case_balanced":case_balanced(by_case),
            "ivanka_vs_original_rivals":by_rival}


def case_balanced(by_case):
    """Each case with compatible pairs gets equal weight; no independence claim."""
    totals=[sum(row.values()) for row in by_case.values()]
    decisive=[row["same"]+row["reversed"] for row in by_case.values()]
    return {"comparable_cases":len(totals),
            "comparable_pairs_per_case":stats(totals),
            "mean_fraction_by_outcome":{
                k:stats([row[k]/n for row,n in zip(by_case.values(),totals,strict=True)])["mean"]
                for k in OUTCOMES[:-1]},
            "decisive_cases":sum(n>0 for n in decisive),
            "mean_reversal_fraction_among_decisive_pairs":stats([
                row["reversed"]/n for row,n in zip(by_case.values(),decisive,strict=True)
                if n])["mean"]}


def compare_ivanka(cases,key):
    result={}
    for rival in RIVALS:
        values=[]
        incompatible=0
        for arms in cases.values():
            a,b=arms.get("ivanka",{}),arms.get(rival,{})
            if key not in a or key not in b:
                continue
            if not same_sample(a,b):
                incompatible+=1
                continue
            values.append(advantage(a,b,key))
        result[rival]={**stats(values),"wins":sum(sign(v)==1 for v in values),
                       "losses":sum(sign(v)==-1 for v in values),
                       "ties":sum(sign(v)==0 for v in values),
                       "incompatible_input":incompatible}
    return result


def common_panel(cases,cohort):
    """Compare every ordering on exactly the same complete arms."""
    keys=("seeded","fixed","fitted","held_out")
    if cohort=="real":
        keys+=("alignment",)
    panel={alias:{tool:a for tool,a in arms.items()
                  if all(number(a.get(k)) for k in keys)}
           for alias,arms in cases.items()}
    ordering={left+"_vs_"+right:compare_orders(panel,left,right)
              for left,right in combinations(keys,2)}
    counts=next(iter(ordering.values()))["outcomes"]
    return {"required_metrics":list(keys),
            "complete_arms":sum(map(len,panel.values())),
            "cases_with_complete_arms":sum(bool(a) for a in panel.values()),
            "eligible_pairs":sum(counts.values()),
            "comparable_pairs":sum(counts.values())-counts["incompatible_input"],
            "incompatible_pairs":counts["incompatible_input"],
            "ordering":ordering,
            "ivanka_vs_original_rivals":{k:compare_ivanka(panel,k) for k in keys}}


def summarize_stage(cases,cohort):
    keys=METRICS if cohort=="real" else tuple(k for k in METRICS if k!="alignment")
    count={k:{"arms":0,"cases":0} for k in keys}
    differences=defaultdict(list)
    for arms in cases.values():
        for k in keys:
            n=sum(k in a for a in arms.values())
            count[k]["arms"]+=n
            count[k]["cases"]+=bool(n)
        for a in arms.values():
            for left,right in DIFFERENCES:
                if left in a and right in a:
                    differences[(left,right)].append(a[left]-a[right])
    return {"source_bound_stages":sum(map(len,cases.values())),
            "cases_with_source":len(cases),"metrics":count,
            "common_panel":common_panel(cases,cohort),
            "within_arm_differences":{left+"_minus_"+right:stats(differences[(left,right)])
                                      for left,right in DIFFERENCES},
            "ordering":{left+"_vs_"+right:compare_orders(cases,left,right)
                        for left,right in ORDERS if left in keys and right in keys},
            "ivanka_vs_original_rivals":{k:compare_ivanka(cases,k)
                                        for k in ("fixed","fitted","held_out")}}


def summarize(report):
    rows=stages(report)
    return {"schema":SCHEMA,"qualification_claim":False,"tie_tolerance":TOLERANCE,
            "scope":"canonical source-bound stages; same input and original pair sample",
            "limitations":"partial, nonrandom coverage; per-case pair counts, not independent observations; fixed and fitted priors differ; cross-fitting weights does not hold assembly out",
            "cohorts":{cohort:{stage:summarize_stage(cases,cohort)
                                for stage,cases in ss.items()} for cohort,ss in rows.items()}}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot-repository",type=Path)
    parser.add_argument("--snapshot")
    a=parser.parse_args()
    fixed.require((a.snapshot_repository is None)==(a.snapshot is None),
                  "both local signed repository and exact snapshot commit are required")
    if a.snapshot_repository is not None:
        tip=a.snapshot
        frame=branch_data.read_local_commit(a.snapshot_repository,tip)
    else:
        with tempfile.TemporaryDirectory(prefix="paired-likelihood-comparison-") as directory:
            branch=branch_data.Branch(directory)
            tip=branch.tip()
            fixed.require(tip is not None,"signed benchmark-data unavailable")
            frame=branch.read(tip)
    report=json.loads(branch_data.unpack(frame)["runs.json"])
    print(json.dumps({"snapshot_commit":tip,**summarize(report)},sort_keys=True,allow_nan=False))


if __name__=="__main__":
    main()
