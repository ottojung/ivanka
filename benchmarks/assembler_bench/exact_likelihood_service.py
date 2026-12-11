"""Bounded, restartable exact likelihood backfill from signed benchmark snapshots.

Scheduling state is not measurement evidence. The same source-bound worker
writes the only proofs accepted by publication. The supervisor never
launches assemblers or modifies original data.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import json
import math
import os
from pathlib import Path
import signal
import stat
import tempfile
import time

from . import branch_data, diagnostic_pool
from . import abundance_likelihood as mle
from . import abundance_likelihood_worker as mle_worker
from . import exact_likelihood as exact
from . import exact_likelihood_worker as worker
from . import read_metrics_core as core
from . import read_metrics_cache as cache

SCHEMA="ivanka.exact-likelihood-backfill-scheduler.v1"
RETRY_SECONDS=3600
MAX_STATE_KEYS=50_000
REFRESH_SECONDS=600


def stage_token(job,stage):
    """Retry identity is source- and stage-specific, not a mutable alias."""
    prior=job.get("prior_refusals",{}).get(stage)
    return exact.digest({"binding":exact.stage_binding(job["base"],stage),
                         "retry":exact.digest(prior) if prior is not None else None})


def abundance_token(job,stage):
    """A fitted proof has its own policy identity, not a fixed-prior retry."""
    exact.require(not job.get("prior_refusals"),"abundance retries need a separate policy")
    return exact.digest(mle.binding(job["base"],stage))


class Scheduler:
    def __init__(self,root):
        self.root=cache.private_directory(root)
        self.path=self.root/"attempts.json"

    def read(self,now):
        if not self.path.exists() and not self.path.is_symlink():
            return {"schema":SCHEMA,"cursor":0,"cooldown":{}}
        info=self.path.lstat()
        exact.require(self.path.resolve()==self.path and stat.S_ISREG(info.st_mode)
                      and info.st_uid==os.getuid() and not info.st_mode&0o077,
                      "unsafe scheduler state")
        doc=json.loads(self.path.read_bytes())
        exact.require(set(doc)=={"schema","cursor","cooldown"} and doc["schema"]==SCHEMA
                      and type(doc["cursor"]) is int and doc["cursor"]>=0
                      and isinstance(doc["cooldown"],dict) and len(doc["cooldown"])<=MAX_STATE_KEYS,
                      "invalid scheduler state")
        for key,until in doc["cooldown"].items():
            exact.require(isinstance(key,str) and len(key)==64
                          and all(c in "0123456789abcdef" for c in key)
                          and type(until) in (int,float) and math.isfinite(until),
                          "invalid scheduler cooldown")
        # A wall-clock correction cannot indefinitely strand old requests.
        doc["cooldown"]={k:min(v,now+RETRY_SECONDS) for k,v in doc["cooldown"].items()
                         if v>now}
        return doc

    def write(self,doc):
        exact.require(len(doc["cooldown"])<=MAX_STATE_KEYS,"scheduler state capacity exceeded")
        fd,name=tempfile.mkstemp(prefix=".scheduler-",dir=self.root)
        p=Path(name)
        try:
            with os.fdopen(fd,"wb") as stream:
                stream.write(cache.encode(doc)+b"\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(p,self.path)
            dfd=os.open(self.root,os.O_RDONLY|os.O_DIRECTORY)
            try:
                os.fsync(dfd)
            finally:
                os.close(dfd)
        finally:
            p.unlink(missing_ok=True)


def outstanding(job,stage,store):
    proof=store.get(job["base"],stage)
    prior=job.get("prior_refusals",{}).get(stage)
    return proof==prior if prior is not None else proof is None


def eligible_groups(groups,store,doc,now,*,token_for=stage_token):
    """Filter each stage independently; one missing source cannot starve peers."""
    for group in groups:
        remaining=[]
        for job in group:
            stages=[stage for stage in job["stages"] if outstanding(job,stage,store)
                    and doc["cooldown"].get(token_for(job,stage),0)<=now]
            if stages:
                remaining.append({**job,"stages":stages})
        if remaining:
            yield remaining


def choose(groups,store,doc,now,limit,*,token_for=stage_token):
    """Three physical case groups per synthetic, with work-conserving fallback."""
    buckets={"real":[],"synthetic":[]}
    present={g[0]["base"]["source"]["cohort"] for g in groups}
    for group in eligible_groups(groups,store,doc,now,token_for=token_for):
        source=group[0]["base"]["source"]
        bucket=buckets[source["cohort"]]
        if len(bucket)<limit:
            bucket.append(group)
        if all(len(buckets[c])>=limit for c in present):
            break
    selected=[]
    cursor=doc["cursor"]
    while len(selected)<limit and any(buckets.values()):
        preferred="synthetic" if cursor%4==3 else "real"
        alternate="real" if preferred=="synthetic" else "synthetic"
        key=preferred if buckets[preferred] else alternate
        selected.append(buckets[key].pop(0))
        cursor+=1
    return selected


def record_completion(group,store,doc,now,*,token_for=stage_token):
    """Re-read the actual durable cache; stdout alone cannot prove success."""
    for job in group:
        for stage in job["stages"]:
            token=token_for(job,stage)
            if outstanding(job,stage,store):
                doc["cooldown"][token]=now+RETRY_SECONDS
            else:
                doc["cooldown"].pop(token,None)
    doc["cursor"]+=1


def signed_groups(store,*,cohort=None,aliases=(),tools=(),retry_budget=False,fit_abundance=False,
                  retry_import_lock=None):
    """Fetch one exact signed snapshot in an isolated, disposable repository."""
    exact.require(type(fit_abundance) is bool and not (fit_abundance and retry_budget),
                  "budget retry is only available for fixed-prior likelihood")
    with tempfile.TemporaryDirectory(prefix="exact-backfill-snapshot-") as tmp:
        branch=branch_data.Branch(tmp)
        tip=branch.tip()
        exact.require(tip is not None,"signed benchmark-data unavailable")
        frame=branch.read(tip)
        report=branch_data.unpack_report(frame)
        exact.validate_report(report)
        if fit_abundance:
            mle.validate_report(report)
        if retry_import_lock is not None:
            exact.require(not fit_abundance, "retry import is fixed-prior only")
            from . import exact_likelihood_retry_queue as imports
            imports.consume_pending(report, tip, store, retry_import_lock)
        groups=worker.jobs(report,store,cohort=cohort,aliases=aliases,tools=tools,
                           retry_budget=retry_budget)
        return tip,groups


def refresh_groups(store, previous, *, cohort=None, aliases=(), tools=(),
                   retry_budget=False, fit_abundance=False, retry_import_lock=None):
    """Refresh signed groups, retaining the prior list across version skew.

    A newer transport generation is retryable version skew: the publisher
    may be ahead of this checkout. Corruption and identity errors still
    propagate, and a skewed frame is never treated as progress.
    """
    marker = ("ABUNDANCE_BACKFILL_SNAPSHOT_UNSUPPORTED" if fit_abundance
              else "EXACT_BACKFILL_SNAPSHOT_UNSUPPORTED")
    try:
        tip, groups = signed_groups(store, cohort=cohort, aliases=aliases, tools=tools,
                                    retry_budget=retry_budget, fit_abundance=fit_abundance,
                                    retry_import_lock=retry_import_lock)
    except branch_data.UnsupportedSnapshot as error:
        print(marker, str(error), flush=True)
        return None, previous, error
    return tip, groups, None


def run(options,px_root,sibling,pin,versions,cache_root,*,workers=1,limit=None,
        cohort=None,aliases=(),tools=(),retry_budget=False,fit_abundance=False,
        once=False,stopping=lambda:False,accept_retry_imports=False):
    exact.require(type(workers) is int and 1<=workers<=2,"exact service requires one or two workers")
    exact.require(limit is None or type(limit) is int and limit>=1,"invalid service group limit")
    exact.require(type(fit_abundance) is bool and not (fit_abundance and retry_budget),
                  "budget retry is only available for fixed-prior likelihood")
    exact.require(type(accept_retry_imports) is bool and not (fit_abundance and accept_retry_imports),
                  "retry import is fixed-prior only")
    root=Path(cache_root)
    if fit_abundance:
        mle.verify_implementation()
        exact.require(not (root/"budget-upgrades").exists() and
                      not (root/"budget-upgrades").is_symlink(),"fixed-prior cache cannot hold fitted proofs")
        store=mle.Cache(root)
        execution=mle_worker
        token_for=abundance_token
    else:
        # Existing fixed-prior caches always have this child. Do not turn
        # an existing nonempty fitted cache into a mixed-policy directory.
        exact.require((root/"budget-upgrades").is_dir() or not any(root.glob("*.json")),
                      "existing nonempty cache lacks fixed-prior layout")
        store=exact.Cache(root)
        execution=worker
        token_for=stage_token
    for p in (*options.values(),px_root):
        if isinstance(p,Path) and p.is_dir():
            exact.require(not store.root.is_relative_to(p.resolve()),"cache inside source root")
    scheduler=Scheduler(store.root/"scheduler")
    completed=0
    with exact.controller_lock(store.root) as controller, ProcessPoolExecutor(max_workers=workers,
            **diagnostic_pool.kwargs(controller, execution.initialize,
                (options,px_root,sibling,pin,versions,store.root))) as pool:
        groups=[]
        refresh_at=0.
        idle_announced=False
        while not stopping():
            if time.monotonic()>=refresh_at:
                tip,groups,skew=refresh_groups(
                    store,groups,cohort=cohort,aliases=aliases,tools=tools,
                    retry_budget=retry_budget,fit_abundance=fit_abundance,
                    retry_import_lock=controller if accept_retry_imports else None)
                refresh_at=time.monotonic()+REFRESH_SECONDS
                if skew is None:
                    print("ABUNDANCE_BACKFILL_SNAPSHOT" if fit_abundance else "EXACT_BACKFILL_SNAPSHOT",
                          tip,"groups",len(groups),flush=True)
                idle_announced=False
            now=time.time()
            doc=scheduler.read(now)
            n=workers if limit is None else min(workers,limit-completed)
            if n<=0:
                return
            batch=choose(groups,store,doc,now,n,token_for=token_for)
            if not batch:
                if not idle_announced:
                    print("ABUNDANCE_BACKFILL_IDLE" if fit_abundance else "EXACT_BACKFILL_IDLE",
                          len(doc["cooldown"]),flush=True)
                    idle_announced=True
                if once:
                    return
                # Recheck time and shutdown; no immediate retry of missing sources.
                time.sleep(min(10,max(0.,refresh_at-time.monotonic())))
                continue
            idle_announced=False
            futures={pool.submit(execution.process,group):group for group in batch}
            for future in as_completed(futures):
                group=futures[future]
                for row in future.result():
                    print(json.dumps(row,sort_keys=True,allow_nan=False),flush=True)
                record_completion(group,store,doc,time.time(),token_for=token_for)
                scheduler.write(doc)
                completed+=1
            if limit is not None and completed>=limit:
                return


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    core.arguments(parser)
    parser.add_argument("--px-root",type=Path,required=True)
    parser.add_argument("--sibling-registry",type=Path)
    parser.add_argument("--sibling-sha256")
    parser.add_argument("--registry-versions",type=Path)
    parser.add_argument("--cache",type=Path,required=True)
    parser.add_argument("--workers",type=int,default=1)
    parser.add_argument("--limit",type=int)
    parser.add_argument("--cohort",choices=("real","synthetic"))
    parser.add_argument("--alias",action="append",default=[])
    parser.add_argument("--tool",action="append",default=[])
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument("--retry-budget",action="store_true")
    mode.add_argument("--fit-abundance",action="store_true",
                      help="separate fitted/cross-fitted exact-component cache")
    parser.add_argument("--once",action="store_true")
    parser.add_argument("--accept-retry-imports", action="store_true",
                        help="opt-in fixed-prior imports at signed refresh/batch boundaries")
    a=vars(parser.parse_args())
    keys=("px_root","sibling_registry","sibling_sha256","registry_versions","cache",
          "workers","limit","cohort","alias","tool","retry_budget","fit_abundance","once",
          "accept_retry_imports")
    root,sibling,pin,versions,cache_root,workers,limit,cohort,aliases,tools,retry_budget,fit_abundance,once,accept_retry_imports=(a.pop(k) for k in keys)
    stopping=False
    def stop(_sig,_frame):
        nonlocal stopping
        stopping=True
    old=signal.signal(signal.SIGTERM,stop)
    try:
        run(a,root,sibling,pin,versions,cache_root,workers=workers,limit=limit,
            cohort=cohort,aliases=aliases,tools=tools,retry_budget=retry_budget,
            fit_abundance=fit_abundance,once=once,stopping=lambda:stopping,
            accept_retry_imports=accept_retry_imports)
    finally:
        signal.signal(signal.SIGTERM,old)


if __name__=="__main__":
    main()
