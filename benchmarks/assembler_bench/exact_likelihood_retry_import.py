"""Import completed independently verified retry proofs from an isolated cache.

Only immutable retry proofs for already recorded primary refusals may enter
the destination. Both caches must be owner-controlled; the signed snapshot
provides the stage identities and constrains any already-published proof. No assembler or
likelihood calculation is executed here.
"""
import argparse
import json
from pathlib import Path

from . import branch_data
from . import exact_likelihood as exact
from . import read_metrics_archive_publication as archive_pub
from . import read_metrics_publication as px_pub


def import_retries(report, source, destination):
    exact.require(source.root!=destination.root
                  and source.root not in destination.root.parents
                  and destination.root not in source.root.parents,
                  "retry caches must be distinct and nonnested")
    exact.validate_report(report)
    with exact.controller_lock(destination.root):
        # Source is independently locked too: never import an unfinished batch.
        with exact.controller_lock(source.root):
            remaining={p.name for p in source.upgrades.iterdir()}
            plans=[]
            for run in report["runs"]:
                if run["cohort"] not in ("real","synthetic"):
                    continue
                for row in run["samples"]:
                    for tool in run["tools"]:
                        base=exact.base_proof(row,tool)
                        if base is None:
                            continue
                        for stage in exact.STAGES:
                            if base["stages"][stage]["status"]!="measured":
                                continue
                            name=exact.digest(exact.stage_binding(base,stage))+".json"
                            if name not in remaining:
                                continue
                            exact.row_identity(run,row,tool,base)
                            if tool in row.get(archive_pub.KEY,{}):
                                archive_pub.validate_row(run,row,tool,base)
                            else:
                                s=base["source"]
                                case={"cohort":s["cohort"],"canonical_alias":s["alias"],
                                      "image_sha256":s["image_sha256"],"input_sha256":s["reads"],
                                      "output_sha256":s["covered_sha256"],"outcome":"success",
                                      "diagnostics":px_pub.proof_values(base),px_pub.KEY:base}
                                px_pub.validate(case,tool)
                            retry=source.get(base,stage)
                            exact.require(retry is not None and retry["schema"]==exact.RETRY_SCHEMA,
                                          "retry file does not contain a complete retry")
                            published=row.get(exact.KEY,{}).get(tool,{}).get(stage)
                            exact.require(published is None or published==retry
                                          or exact.is_budget_retry(published,retry),
                                          "signed exact primary differs from isolated retry")
                            existing=destination.get(base,stage)
                            exact.require(existing==retry or exact.is_budget_retry(existing,retry),
                                          "destination lacks matching immutable primary refusal")
                            plans.append((base,stage,retry))
                            remaining.remove(name)
            exact.require(not remaining,"isolated cache contains unmatched retry files")
            # Entire batch is validated before writing. A crash mid-append is
            # safe: repeat imports are idempotent, not mutable transactions.
            return {"verified":len(plans),"imported":sum(destination.put(*p) for p in plans)}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",type=Path,required=True)
    parser.add_argument("--destination",type=Path,required=True)
    parser.add_argument("--snapshot-repository",type=Path,required=True)
    parser.add_argument("--snapshot",required=True)
    a=parser.parse_args()
    frame=branch_data.read_local_commit(a.snapshot_repository,a.snapshot)
    report=json.loads(branch_data.unpack(frame)["runs.json"])
    result=import_retries(report,exact.Cache(a.source),exact.Cache(a.destination))
    print(json.dumps({"snapshot":a.snapshot,**result},sort_keys=True),flush=True)


if __name__=="__main__":
    main()
