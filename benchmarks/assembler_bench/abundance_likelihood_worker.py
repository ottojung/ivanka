"""Bounded exact-component MLE diagnostics over authenticated retained stages."""
import argparse
import json
from pathlib import Path

from . import abundance_likelihood as mle
from . import branch_data
from . import exact_likelihood as exact
from . import exact_likelihood_worker as worker
from . import read_metrics_core as core


def measure_once(source,group,*,histogram=False):
    mle.verify_implementation()
    with worker.authenticated_group(source,group) as (pairs,bound):
        memo={}
        plans=[]
        # Distinct bindings may share identical assemblies, but the
        # proof always binds each stage's own source.
        for job,(_,stages) in zip(group,bound,strict=True):
            stage_plan={}
            for stage,seqs in stages.items():
                key=tuple(sorted(seqs))
                memo.setdefault(key,(job["base"],stage,key))
                stage_plan[stage]=key
            plans.append(stage_plan)
        if histogram:
            values=mle.evaluate_many(memo.values(),pairs)
        else:
            values=[mle.evaluate(base,stage,seqs,pairs)
                    for base,stage,seqs in memo.values()]
        memo=dict(zip(memo,values,strict=True))
        outputs=[]
        for job,plan in zip(group,plans,strict=True):
            results={}
            for stage,key in plan.items():
                p={**memo[key],"binding_sha256":exact.digest(mle.binding(job["base"],stage))}
                mle.validate(p,job["base"],stage)
                results[stage]=p
            outputs.append(results)
    mle.verify_implementation()
    return outputs


def measure_group(source,store,group):
    first=measure_once(source,group,histogram=True)
    second=measure_once(source,group)
    exact.require(first==second,"abundance likelihood recomputation differs")
    for job,proofs in zip(group,second,strict=True):
        for stage,p in proofs.items():
            store.put(job["base"],stage,p)
    return second


def process_group(source,store,group):
    """One bounded case group; preserve valid peers when one arm fails."""
    rows=[]
    usable=[]
    for job in group:
        try:
            source.bind(job)
            usable.append(job)
        except (OSError,ValueError,KeyError,TypeError,RuntimeError) as exc:
            rows.append({"source":job["base"]["source"],"status":"unavailable",
                         "reason":type(exc).__name__})
    if not usable:
        return rows
    try:
        results=measure_group(source,store,usable)
    except (OSError,ValueError,KeyError,TypeError,RuntimeError):
        for job in usable:
            try:
                results=measure_group(source,store,[job])
            except (OSError,ValueError,KeyError,TypeError,RuntimeError) as exc:
                rows.append({"source":job["base"]["source"],"status":"unavailable",
                             "reason":type(exc).__name__})
            else:
                rows.append({"source":job["base"]["source"],"status":"verified",
                             "stages":results[0]})
    else:
        rows.extend({"source":job["base"]["source"],"status":"verified","stages":proofs}
                    for job,proofs in zip(usable,results,strict=True))
    return rows


STATE=None


def initialize(options,px_root,sibling,pin,versions,root):
    global STATE
    STATE=worker.Sources(options,px_root,sibling,pin,versions),mle.Cache(root)


def process(group):
    source,store=STATE
    return process_group(source,store,group)


def run(options,px_root,sibling,pin,versions,root,report,*,limit,cohort=None,aliases=(),tools=()):
    exact.require(type(limit) is int and limit>=1,"explicit bounded MLE group limit required")
    store=mle.Cache(root)
    for p in (*options.values(),px_root):
        if isinstance(p,Path) and p.is_dir():
            exact.require(not store.root.is_relative_to(p.resolve()),"cache inside source root")
    with exact.controller_lock(store.root):
        groups=worker.select_groups(worker.jobs(report,store,cohort=cohort,aliases=aliases,tools=tools),
                                    limit=limit)
        print("ABUNDANCE_LIKELIHOOD_GROUPS",len(groups),flush=True)
        source=worker.Sources(options,px_root,sibling,pin,versions)
        for group in groups:
            for row in process_group(source,store,group):
                print(json.dumps(row,sort_keys=True,allow_nan=False),flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    core.arguments(p)
    p.add_argument("--px-root",type=Path,required=True)
    p.add_argument("--sibling-registry",type=Path)
    p.add_argument("--sibling-sha256")
    p.add_argument("--registry-versions",type=Path)
    p.add_argument("--cache",type=Path,required=True)
    p.add_argument("--snapshot-repository",type=Path,required=True)
    p.add_argument("--snapshot",required=True)
    p.add_argument("--limit",type=int,required=True)
    p.add_argument("--cohort",choices=("real","synthetic"))
    p.add_argument("--alias",action="append",default=[])
    p.add_argument("--tool",action="append",default=[])
    a=vars(p.parse_args())
    names=("px_root","sibling_registry","sibling_sha256","registry_versions","cache",
           "snapshot_repository","snapshot","limit","cohort","alias","tool")
    root,sibling,pin,versions,store,repo,commit,limit,cohort,aliases,tools=(a.pop(k) for k in names)
    report=json.loads(branch_data.unpack(branch_data.read_local_commit(repo,commit))["runs.json"])
    exact.validate_report(report)
    mle.validate_report(report)
    run(a,root,sibling,pin,versions,store,report,limit=limit,cohort=cohort,aliases=aliases,tools=tools)


if __name__=="__main__":
    main()
