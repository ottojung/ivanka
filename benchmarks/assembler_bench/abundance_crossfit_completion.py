"""Recompute and import older uncertified fits or cross-fits without rewriting primary proofs."""
import argparse
import json
from pathlib import Path

from . import abundance_likelihood as mle
from . import abundance_likelihood_worker as fitted_worker
from . import branch_data
from . import exact_likelihood as exact
from . import exact_likelihood_worker as worker
from . import read_metrics_core as core


def distinct(source,destination):
    exact.require(source.root!=destination.root
                  and not source.root.is_relative_to(destination.root)
                  and not destination.root.is_relative_to(source.root),
                  "crossfit caches must be distinct and nonnested")


def validated_jobs(report,select,**filters):
    exact.validate_report(report)
    mle.validate_report(report)

    class Selection:
        def get(self,base,stage):
            return None if select(base,stage) else True

    # The shared signed-job validator independently checks archive/PX rows.
    return worker.jobs(report,Selection(),**filters)


def signed_proofs(report):
    """Canonical rows only; the combined view is validated but not counted."""
    return {p["binding_sha256"]:p
            for run in report["runs"] if run["cohort"] in ("real","synthetic")
            for row in run["samples"] for stages in row.get(mle.KEY,{}).values()
            for p in stages.values()}


def measure_group(sources,primary,isolated,group,*,signed=None,recover_uncertified=False):
    """Both full calculations must agree; only additive completions persist."""
    before={(i,s):primary.get(job["base"],s)
            for i,job in enumerate(group) for s in job["stages"]}
    eligible=mle.can_complete_fit if recover_uncertified else mle.can_complete_crossfit
    exact.require(all(eligible(p) for p in before.values()),
                  "abundance primary no longer eligible for requested completion")
    if signed is not None:
        exact.require(all(signed.get(p["binding_sha256"],p)==p for p in before.values()),
                      "crossfit cache primary differs from signed snapshot")
    first=fitted_worker.measure_once(sources,group,histogram=True)
    second=fitted_worker.measure_once(sources,group)
    exact.require(first==second,"crossfit completion recomputation differs")
    results=[]
    for i,(job,proofs) in enumerate(zip(group,second,strict=True)):
        base=job["base"]
        for stage in job["stages"]:
            prior=before[i,stage]
            p=proofs[stage]
            exact.require(primary.get(base,stage)==prior,
                          "crossfit primary changed during recomputation")
            result={"source":base["source"],"stage":stage}
            if recover_uncertified:
                if p["status"]!="measured" or p["uniform_nll"]!=prior["uniform_nll"]:
                    results.append({**result,"status":"still_incomplete"})
                    continue
                completion=mle.complete_fit(prior,p,base,stage)
            else:
                if p["held_out_nll"] is None or p["fit_nll"]!=prior["fit_nll"]:
                    results.append({**result,"status":"still_incomplete"})
                    continue
                completion=mle.complete_crossfit(prior,p,base,stage)
            previous=isolated.get(base,stage)
            exact.require(previous in (None,prior,completion),
                          "isolated completion differs")
            if previous is None:
                isolated.put(base,stage,prior)
            isolated.put(base,stage,completion)
            results.append({**result,"status":"verified","proof":completion})
    return results


def measure(report,sources,primary,isolated,*,limit,cohort=None,aliases=(),tools=(),recover_uncertified=False):
    distinct(primary,isolated)
    exact.require(type(limit) is int and limit>=1,"explicit crossfit group limit required")
    mle.verify_implementation()
    with exact.controller_lock(isolated.root):
        eligible=mle.can_complete_fit if recover_uncertified else mle.can_complete_crossfit
        groups=validated_jobs(report,lambda b,s:eligible(primary.get(b,s))
                              and (isolated.get(b,s) or {}).get("schema") not in mle.COMPLETION_SCHEMAS,
                              cohort=cohort,aliases=aliases,tools=tools)
        signed=signed_proofs(report)
        results=[]
        for group in groups[:limit]:
            try:
                rows=measure_group(sources,primary,isolated,group,signed=signed,
                                   recover_uncertified=recover_uncertified)
            except (OSError,ValueError,KeyError,TypeError,RuntimeError) as exc:
                rows=[]
                for job in group:
                    try:
                        rows.extend(measure_group(sources,primary,isolated,[job],signed=signed,
                                                  recover_uncertified=recover_uncertified))
                    except (OSError,ValueError,KeyError,TypeError,RuntimeError) as arm_exc:
                        rows.append({"source":job["base"]["source"],"status":"unavailable",
                                     "reason":type(arm_exc).__name__})
                if not rows:
                    raise exc
            results.extend(rows)
        return results


def import_completions(report,source,destination):
    """Import only source-matched completions into a cache with the old proof."""
    distinct(source,destination)
    with exact.controller_lock(destination.root),exact.controller_lock(source.root):
        remaining={p.name for p in source.completions.iterdir()}
        fits={p.name for p in source.fit_completions.iterdir()}
        exact.require(not remaining & fits,"multiple abundance completion files")
        remaining.update(fits)
        plans=[]
        groups=validated_jobs(report,lambda b,s:source.path(b,s,completion=True).name in remaining)
        signed=signed_proofs(report)
        for group in groups:
            for job in group:
                base=job["base"]
                for stage in job["stages"]:
                    name=source.path(base,stage,completion=True).name
                    completion=source.get(base,stage)
                    exact.require(completion is not None and completion["schema"] in mle.COMPLETION_SCHEMAS,
                                  "isolated completion file is invalid")
                    published=signed.get(completion["binding_sha256"])
                    exact.require(published is None or published==completion
                                  or mle.is_completion(published,completion),
                                  "signed crossfit primary differs from isolated completion")
                    existing=destination.get(base,stage)
                    exact.require(existing==completion or mle.is_completion(existing,completion),
                                  "destination lacks matching immutable primary proof")
                    plans.append((base,stage,completion))
                    remaining.remove(name)
        exact.require(not remaining,"isolated cache contains unmatched completion files")
        return {"verified":len(plans),"imported":sum(destination.put(*p) for p in plans)}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    commands=parser.add_subparsers(dest="command",required=True)
    calculate=commands.add_parser("measure")
    core.arguments(calculate)
    calculate.add_argument("--px-root",type=Path,required=True)
    calculate.add_argument("--sibling-registry",type=Path)
    calculate.add_argument("--sibling-sha256")
    calculate.add_argument("--registry-versions",type=Path)
    calculate.add_argument("--limit",type=int,required=True)
    calculate.add_argument("--recover-uncertified",action="store_true",
                           help="select older uncertified in-sample fits instead of missing cross-fits")
    calculate.add_argument("--cohort",choices=("real","synthetic"))
    calculate.add_argument("--alias",action="append",default=[])
    calculate.add_argument("--tool",action="append",default=[])
    promote=commands.add_parser("import")
    for p in (calculate,promote):
        p.add_argument("--source",type=Path,required=True)
        p.add_argument("--destination",type=Path,required=True)
        p.add_argument("--snapshot-repository",type=Path,required=True)
        p.add_argument("--snapshot",required=True)
    args=vars(parser.parse_args())
    command,source,destination,repo,commit=(args.pop(k) for k in
        ("command","source","destination","snapshot_repository","snapshot"))
    report=json.loads(branch_data.unpack(branch_data.read_local_commit(repo,commit))["runs.json"])
    if command=="import":
        result=import_completions(report,mle.Cache(source),mle.Cache(destination))
    else:
        root,sibling,pin,versions,limit,cohort,aliases,tools,recover_uncertified=(args.pop(k) for k in
            ("px_root","sibling_registry","sibling_sha256","registry_versions","limit","cohort","alias","tool","recover_uncertified"))
        for p in (*args.values(),root):
            if isinstance(p,Path) and p.is_dir():
                exact.require(not destination.resolve().is_relative_to(p.resolve()),
                              "completion cache inside source root")
        sources=worker.Sources(args,root,sibling,pin,versions)
        result=measure(report,sources,mle.Cache(source,readonly=True),mle.Cache(destination),limit=limit,
                       cohort=cohort,aliases=aliases,tools=tools,recover_uncertified=recover_uncertified)
    print(json.dumps({"snapshot":commit,"result":result},sort_keys=True,allow_nan=False),flush=True)


if __name__=="__main__":
    main()
