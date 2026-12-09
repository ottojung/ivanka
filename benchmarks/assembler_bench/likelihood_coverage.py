"""Count source-bound exact likelihood coverage, never infer values from logs.

The signed-snapshot denominator is the set of authenticated prior
read-metric stages, not all hypothetical assembler/sample combinations.
Canonical cohorts are counted once. Fixed-prior and fitted likelihood,
including held-out scores and explicit refusals, stay separate.
"""
import argparse
import json
from pathlib import Path
import tempfile

from . import abundance_likelihood as fitted
from . import branch_data
from . import exact_likelihood as fixed

FIXED_STATUSES=("missing","measured","budget_exceeded","no_reads")
FITTED_STATUSES=("missing","measured","budget_exceeded","matrix_exceeded","uncertified","no_reads")


def empty():
    return {c:{stage:{"eligible":0,
                      "fixed":dict.fromkeys(FIXED_STATUSES,0),
                      "fitted":dict.fromkeys(FITTED_STATUSES,0),
                      "fixed_retry_proofs":0,"cross_fitted_measured":0,
                      "cross_fitted_missing":0,"cross_fitted_not_applicable":0,
                      "recoverable_older_fit":0,"recoverable_older_crossfit":0,
                      "fit_completion_proofs":0,"crossfit_completion_proofs":0}
               for stage in fixed.STAGES} for c in ("real","synthetic")}


def count(bucket,p,q):
    bucket["eligible"]+=1
    bucket["fixed"][p["status"] if p else "missing"]+=1
    bucket["fitted"][q["status"] if q else "missing"]+=1
    if p and p["schema"]==fixed.RETRY_SCHEMA:
        bucket["fixed_retry_proofs"]+=1
    if q is not None:
        if q["held_out_nll"] is not None:
            bucket["cross_fitted_measured"]+=1
        elif q["status"]=="measured":
            bucket["cross_fitted_missing" if q["pairs"]>=2 else "cross_fitted_not_applicable"]+=1
        bucket["recoverable_older_fit"]+=fitted.can_complete_fit(q)
        bucket["recoverable_older_crossfit"]+=fitted.can_complete_crossfit(q)
        bucket["fit_completion_proofs"]+=q["schema"]==fitted.FIT_COMPLETION_SCHEMA
        bucket["crossfit_completion_proofs"]+=q["schema"]==fitted.COMPLETION_SCHEMA


def summarize(report,*,fixed_store=None,fitted_store=None):
    """Return signed counts, optionally also independently validated cache counts."""
    fixed.validate_report(report)
    fitted.validate_report(report)
    signed=empty()
    cached=empty() if fixed_store is not None or fitted_store is not None else None
    ahead={"fixed":0,"fitted":0}
    seen=set()
    for run in report["runs"]:
        cohort=run["cohort"]
        if cohort not in signed or run.get("archive"):
            continue
        for row in run["samples"]:
            for tool in run["tools"]:
                base=fixed.base_proof(row,tool)
                if base is None:
                    continue
                fixed.row_identity(run,row,tool,base)
                for stage in fixed.STAGES:
                    if base["stages"][stage]["status"]!="measured":
                        continue
                    token=(cohort,row["alias"],tool,stage)
                    fixed.require(token not in seen,"duplicate likelihood coverage stage")
                    seen.add(token)
                    p=row.get(fixed.KEY,{}).get(tool,{}).get(stage)
                    q=row.get(fitted.KEY,{}).get(tool,{}).get(stage)
                    count(signed[cohort][stage],p,q)
                    if cached is None:
                        continue
                    a=fixed_store.get(base,stage) if fixed_store is not None else p
                    b=fitted_store.get(base,stage) if fitted_store is not None else q
                    fixed.require(p is None or p==a or fixed.is_budget_retry(p,a),
                                  "signed fixed likelihood proof missing or changed in cache")
                    fixed.require(q is None or q==b or fitted.is_completion(q,b),
                                  "signed fitted likelihood proof missing or changed in cache")
                    count(cached[cohort][stage],a,b)
                    ahead["fixed"]+=a is not None and a!=p
                    ahead["fitted"]+=b is not None and b!=q
    result={"denominator":"source-bound prior read-metric stages","signed":signed}
    if cached is not None:
        result.update(cache=cached,cache_ahead=ahead)
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixed-cache",type=Path)
    parser.add_argument("--fitted-cache",type=Path)
    a=parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="likelihood-coverage-") as directory:
        branch=branch_data.Branch(directory)
        tip=branch.tip()
        fixed.require(tip is not None,"signed benchmark-data unavailable")
        report=json.loads(branch_data.unpack(branch.read(tip))["runs.json"])
        result=summarize(report,fixed_store=fixed.Cache(a.fixed_cache,readonly=True) if a.fixed_cache else None,
                         fitted_store=fitted.Cache(a.fitted_cache,readonly=True) if a.fitted_cache else None)
    print(json.dumps({"snapshot_commit":tip,**result},sort_keys=True),flush=True)


if __name__=="__main__":
    main()
