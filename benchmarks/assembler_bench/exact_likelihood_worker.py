"""Read-only bounded exact-likelihood backfill from a signed public snapshot.

Independent calculations share a deterministic original-pair sample within
each case, not between candidates. No existing benchmark outputs are changed.
"""
import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path

from benchmarks import read_metrics_oracle as oracle
from . import branch_data, diagnostic_pool
from . import exact_likelihood as exact
from . import read_metrics_archive_publication as archive_pub
from . import read_metrics_core as core
from . import read_metrics_publication as px_pub
from . import read_metrics_sidecar as px
from . import read_metrics_registry_versions as registry_versions
from . import read_metrics_worker as worker

CFG = oracle.Config()


def jobs(report, store, *, cohort=None, aliases=(), tools=(), retry_budget=False):
    """Only authenticated prior stage proofs; never schedule a failed arm."""
    groups=defaultdict(list)
    seen=set()
    for run in report["runs"]:
        if run["cohort"] not in ("real","synthetic") or (cohort and run["cohort"]!=cohort):
            continue
        for row in run["samples"]:
            alias=row["alias"]
            if aliases and alias not in aliases:
                continue
            for tool in run["tools"]:
                if tools and tool not in tools:
                    continue
                base=exact.base_proof(row,tool)
                if base is None:
                    continue
                exact.row_identity(run,row,tool,base)
                kind="archive" if tool in row.get(archive_pub.KEY,{}) else "px"
                if kind=="archive":
                    archive_pub.validate_row(run,row,tool,base)
                else:
                    s=base["source"]
                    case={"cohort":s["cohort"],"canonical_alias":s["alias"],
                          "image_sha256":s["image_sha256"],"input_sha256":s["reads"],
                          "output_sha256":s["covered_sha256"],"outcome":"success",
                          "diagnostics":px_pub.proof_values(base),px_pub.KEY:base}
                    px_pub.validate(case,tool)
                pending=[]
                refusals={}
                for stage in exact.STAGES:
                    if base["stages"][stage]["status"]!="measured":
                        continue
                    previous=store.get(base,stage)
                    if retry_budget:
                        if (previous and previous["schema"]==exact.SCHEMA
                                and previous["status"]=="budget_exceeded"):
                            pending.append(stage)
                            refusals[stage]=previous
                    elif previous is None:
                        pending.append(stage)
                if pending:
                    key=(run["cohort"],alias,tool)
                    exact.require(key not in seen,"duplicate signed likelihood arm")
                    seen.add(key)
                    groups[key[:2]].append({"kind":kind,"base":base,"stages":pending,
                                            "prior_refusals":refusals})
    return [groups[k] for k in sorted(groups,key=lambda k:hashlib.sha256(":".join(k).encode()).digest())]


class Sources:
    def __init__(self, options, px_root, sibling_path=None, sibling_pin=None, versions_dir=None):
        self.archive=core.CoreArchive(**options)
        self.root=Path(px_root)
        exact.require(bool(sibling_path)==bool(sibling_pin),"sibling registry needs a digest")
        self.sibling=px.SiblingRegistry(sibling_path,sibling_pin) if sibling_path else None
        self.versions=registry_versions.Versions(versions_dir) if versions_dir else None

    def archive_for(self,base):
        pin=base["global_pins"]["extended_registry"]
        if pin==self.archive.global_pins["extended_registry"]:
            return self.archive
        exact.require(self.versions is not None,"historical archive registry unavailable")
        return self.versions.archive(self.archive,pin)

    def sibling_for(self,base):
        pin=base["sibling_registry_sha256"]
        if pin is None:
            return None
        if self.sibling and self.sibling.digest==pin:
            self.sibling.check()
            return self.sibling
        exact.require(self.versions is not None,"historical PX sibling registry unavailable")
        return self.versions.sibling(pin)

    def bind(self,job):
        base=job["base"]
        source=base["source"]
        alias,tool=source["alias"],source["tool"]
        if job["kind"]=="archive":
            ar=self.archive_for(base)
            archive_pub.verify_sources(base,ar)
            actual,evidence,paths,covered,uncovered,upin,kind=ar.sources(alias,tool)
            exact.require(actual==source and evidence==base["archive"],"archive source changed")
            stages={"covered":core.read_stage(covered,source["covered_sha256"],uncovered=False)}
            if uncovered is not None:
                stages["uncovered"]=core.read_stage(uncovered,upin,uncovered=True)
            archive_pub.verify_sources(base,ar)
            return paths,{stage:stages[stage] for stage in job["stages"]}
        exact.require(job["kind"]=="px","unknown exact likelihood source kind")
        paths=worker.source_paths(self.archive,alias)
        inputs={m:px.sha(path) for m,path in zip(("R1","R2"),paths,strict=True)}
        identifier=worker.px_id({"alias":alias,"cohort":source["cohort"],"tool":tool})
        sibling=self.sibling_for(base)
        bound=px.bind(self.root,identifier,inputs,CFG,sibling)
        _,_,actual,seal,records=bound
        exact.require(actual==source and seal==base["terminal_seal_sha256"],
                      "PX original receipt or seal changed")
        for stage,(status,pins,seqs,provenance) in records.items():
            old=base["stages"][stage]
            exact.require((status,pins,provenance)==(old["status"],old["source_sha256"],old["provenance"]),
                          "PX final consensus source changed")
        exact.require(px.bind(self.root,identifier,inputs,CFG,sibling)==bound,
                      "PX source changed while binding")
        if sibling:
            sibling.check()
        return paths,{stage:records[stage][2] for stage in job["stages"]}


@contextmanager
def authenticated_group(source_reader,group):
    """Rebind the entire common original-pair sample before and after use."""
    bound=[source_reader.bind(job) for job in group]
    first=group[0]["base"]
    paths=bound[0][0]
    pins={m:core.sha(path) for m,path in zip(("R1","R2"),paths,strict=True)}
    exact.require(all(b[0]==paths and j["base"]["source"]["reads"]==pins
                      and j["base"]["sampling"]==first["sampling"]
                      and (j["base"]["source"]["cohort"],j["base"]["source"]["alias"])==
                          (first["source"]["cohort"],first["source"]["alias"])
                      for j,b in zip(group,bound,strict=True)),
                  "exact likelihood group does not share original sample")
    pairs,total=oracle.original_pair_sample(*paths,CFG.max_pairs)
    exact.require(first["sampling"]=={"method":"bottom-k","sampled_pairs":len(pairs),
                                      "original_pair_count":total},"original sample differs")
    yield pairs,bound
    exact.require(pins=={m:core.sha(path) for m,path in zip(("R1","R2"),paths,strict=True)}
                  and all(source_reader.bind(job)==b for job,b in zip(group,bound,strict=True)),
                  "exact likelihood sources changed during measurement")



def measure_once(source_reader,group,*,grouped=False):
    """One complete source reread, with bounded exact placement reuse."""
    exact.verify_implementation()
    with authenticated_group(source_reader,group) as (pairs,bound):
        memo={}
        plans=[]
        for job,(_,stages) in zip(group,bound,strict=True):
            stage_plan={}
            for stage,seqs in stages.items():
                # Preserve input strings and multiplicity until the science
                # evaluator validates the assembly and canonicalizes its contigs.
                prior=job.get("prior_refusals",{}).get(stage)
                budget=exact.RETRY_CELL_BUDGET if prior is not None else exact.CELL_BUDGET
                sequences=tuple(sorted(seqs))
                key=(budget,sequences)
                memo.setdefault(key,None)
                stage_plan[stage]=(key,prior)
            plans.append(stage_plan)
        from benchmarks import read_metrics_exact_budget as budget_evaluator
        results=budget_evaluator.evaluate_many(
            (seqs for _,seqs in memo),pairs,CFG,budgets=(budget for budget,_ in memo),
            shared=grouped)
        memo=dict(zip(memo,results,strict=True))
        proofs=[{stage:exact.make_proof(job["base"],stage,memo[key],prior_refusal=prior)
                 for stage,(key,prior) in plan.items()}
                for job,plan in zip(group,plans,strict=True)]
    exact.verify_implementation()
    return proofs


def measure_group(source_reader,store,group):
    # A component-reuse computation followed by the authoritative scalar
    # computation. Only bit-identical verified scalar proofs enter cache.
    first=measure_once(source_reader,group,grouped=True)
    second=measure_once(source_reader,group)
    exact.require(first==second,"independent exact likelihood recomputation differs")
    for job,proofs in zip(group,second,strict=True):
        for stage,proof in proofs.items():
            store.put(job["base"],stage,proof)
    return second


STATE=None


def initialize(options,px_root,sibling_path,sibling_pin,versions_dir,cache_root):
    global STATE
    STATE=Sources(options,px_root,sibling_path,sibling_pin,versions_dir),exact.Cache(cache_root)


def process(group):
    sources,store=STATE
    result=[]
    # One unavailable historical arm does not discard good same-case arms.
    usable=[]
    for job in group:
        try:
            sources.bind(job)
            usable.append(job)
        except (OSError,ValueError,KeyError,TypeError,RuntimeError) as exc:
            result.append({"source":job["base"]["source"],"status":"unavailable",
                           "reason":type(exc).__name__})
    if not usable:
        return result
    try:
        proofs=measure_group(sources,store,usable)
    except (OSError,ValueError,KeyError,TypeError,RuntimeError):
        proofs=[]
        for job in usable:
            try:
                proof=measure_group(sources,store,[job])[0]
            except (OSError,ValueError,KeyError,TypeError,RuntimeError) as exc:
                result.append({"source":job["base"]["source"],"status":"unavailable",
                               "reason":type(exc).__name__})
            else:
                result.append({"source":job["base"]["source"],"status":"verified","stages":proof})
        return result
    return result+[{"source":j["base"]["source"],"status":"verified","stages":p}
                   for j,p in zip(usable,proofs,strict=True)]


def select_groups(groups, *, limit, shard_count=1, shard_index=0):
    """Use stable case shards to prevent blocked cases starving other shards."""
    exact.require(type(limit) is int and limit>=1
                  and type(shard_count) is int and shard_count>=1
                  and type(shard_index) is int and 0<=shard_index<shard_count,
                  "invalid exact backfill shard")
    selected=[]
    for group in groups:
        source=group[0]["base"]["source"]
        key=(source["cohort"]+":"+source["alias"]).encode()
        if int.from_bytes(hashlib.sha256(key).digest(),"big") % shard_count==shard_index:
            selected.append(group)
            if len(selected)==limit:
                break
    return selected


def run(options,px_root,sibling_path,sibling_pin,versions_dir,cache_root,report,
        *,workers=1,limit=1,cohort=None,aliases=(),tools=(),shard_count=1,shard_index=0,
        retry_budget=False):
    exact.require(type(workers) is int and 1<=workers<=2
                  and type(limit) is int and limit>=1,"bounded exact backfill required")
    store=exact.Cache(cache_root)
    for p in (*options.values(),px_root):
        if isinstance(p,Path) and p.is_dir():
            exact.require(not store.root.is_relative_to(p.resolve()),"cache inside source root")
    with exact.controller_lock(store.root) as controller:
        groups=select_groups(jobs(report,store,cohort=cohort,aliases=aliases,tools=tools,retry_budget=retry_budget),
                             limit=limit,shard_count=shard_count,shard_index=shard_index)
        print("EXACT_LIKELIHOOD_GROUPS",len(groups),flush=True)
        with ProcessPoolExecutor(max_workers=workers, **diagnostic_pool.kwargs(
                controller, initialize, (options,px_root,sibling_path,sibling_pin,versions_dir,store.root))) as pool:
            futures=[pool.submit(process,g) for g in groups]
            for future in as_completed(futures):
                for row in future.result():
                    print(json.dumps(row,sort_keys=True,allow_nan=False),flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    core.arguments(parser)
    parser.add_argument("--px-root",type=Path,required=True)
    parser.add_argument("--sibling-registry",type=Path)
    parser.add_argument("--sibling-sha256")
    parser.add_argument("--registry-versions",type=Path)
    parser.add_argument("--cache",type=Path,required=True)
    parser.add_argument("--snapshot-repository",type=Path,required=True)
    parser.add_argument("--snapshot",required=True)
    parser.add_argument("--workers",type=int,default=1)
    parser.add_argument("--limit",type=int,default=1)
    parser.add_argument("--shard-count",type=int,default=1)
    parser.add_argument("--shard-index",type=int,default=0)
    parser.add_argument("--retry-budget",action="store_true",
                        help="retry only existing primary cell-budget refusals at the larger allowance")
    parser.add_argument("--cohort",choices=("real","synthetic"))
    parser.add_argument("--alias",action="append",default=[])
    parser.add_argument("--tool",action="append",default=[])
    a=vars(parser.parse_args())
    names=("px_root","sibling_registry","sibling_sha256","registry_versions","cache",
           "snapshot_repository","snapshot","workers","limit","cohort","alias","tool","shard_count","shard_index","retry_budget")
    root,sibling,pin,versions,cache,repo,commit,workers,limit,cohort,aliases,tools,shard_count,shard_index,retry_budget=(a.pop(k) for k in names)
    frame=branch_data.read_local_commit(repo,commit)
    report=json.loads(branch_data.unpack(frame)["runs.json"])
    run(a,root,sibling,pin,versions,cache,report,workers=workers,limit=limit,
        cohort=cohort,aliases=aliases,tools=tools,shard_count=shard_count,shard_index=shard_index,
        retry_budget=retry_budget)


if __name__=="__main__":
    main()
