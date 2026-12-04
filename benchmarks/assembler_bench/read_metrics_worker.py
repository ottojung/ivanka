"""Continuously backfill new and historical verified final MiCall measurements.

Runs outside benchmark containers and timings. Independent second calculation
is mandatory before committing a proof to the durable private cache.
"""
import argparse
from collections import defaultdict
import json
import hashlib
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
import signal
import time

from . import read_metrics_core as core
from . import read_metrics_archive_publication as archive_pub
from . import read_metrics_publication as px_pub
from . import read_metrics_sidecar as px
from .read_metrics_cache import Cache, jobs_from_site, require

STATE = None


def source_paths(archive,alias):
    if alias in archive.real_aliases:
        case=archive.real_aliases[alias]
        result=[]
        for mate in ("R1","R2"):
            candidates=list((archive.real_data/"samples"/case).glob("*_"+mate+"_001.fastq.gz"))
            require(len(candidates)==1,"original mate missing or ambiguous")
            result.append(core.contained_file(archive.real_data,candidates[0].relative_to(archive.real_data)))
        return result
    entry=archive.synthetic_aliases[alias]
    return [core.contained_file(archive.synthetic_data/entry["id"],"reads/"+m+".fastq.gz")
            for m in ("R1","R2")]


def px_id(job):
    return job["tool"]+"-"+("physical" if job["cohort"]=="real" else "synthetic")+"-PX-"+job["alias"]


def archive_check(job,report):
    require(report["source"]["image_sha256"]==job["image_sha256"]
            and report["archive"]["covered_score"]==job["covered_score"]
            and archive_pub.identity(report["source"])==job["token"],
            "archive job differs from published source")


def px_case(job):
    return {"cohort":job["cohort"],"canonical_alias":job["alias"],"outcome":"success",
            **{k:job[k] for k in ("source_commit","adapter_commit","image_sha256",
                                  "input_sha256","output_sha256")}}


def measure_archive(archive,cache,group):
    alias=group[0]["alias"]
    tools=[j["tool"] for j in group]
    first=archive.collect_many(alias,tools)
    second=archive.collect_many(alias,tools)
    require(first==second,"independent archive metric recomputation differs")
    for job in group:
        report=second[job["tool"]]
        archive_check(job,report)
        proof=archive_pub.make_proof(report)
        cache.put("archive",proof)


def measure_px(archive,root,sibling,cache,group):
    paths=source_paths(archive,group[0]["alias"])
    ids=[px_id(j) for j in group]
    first=px.collect_many(root,ids,*paths,sibling=sibling)
    second=px.collect_many(root,ids,*paths,sibling=sibling)
    require(first==second,"independent PX metric recomputation differs")
    for job in group:
        r=second[px_id(job)]
        require(r["source_commit"]==job["source_commit"] and r["adapter_commit"]==job["adapter_commit"],
                "PX job commit differs")
        # A terminal receipt can become sealed shortly after publication.
        # Defer unsealed new arms until both final stages are independently
        # bound (or until the reviewed historical sibling proof exists).
        require(r["stages"]["uncovered"]["status"]=="measured",
                "uncovered final source not yet verified")
        proof=px_pub.make_proof(r)
        px_pub.attach_proof(px_case(job),job["tool"],proof)
        cache.put("px",proof)


def initialize(options,cache_root,px_root,sibling_path,sibling_pin,versions_dir):
    global STATE
    archive=core.CoreArchive(**options)
    cache=Cache(cache_root)
    root=Path(px_root)
    sibling=px.SiblingRegistry(sibling_path,sibling_pin) if sibling_path else None
    from .read_metrics_registry_versions import Versions
    versions=Versions(versions_dir) if versions_dir else None
    STATE=archive,cache,root,sibling,versions


def process_group(group):
    archive,cache,root,sibling,versions=STATE
    result=[]
    for kind in ("archive","px"):
        jobs=[j for j in group if j["kind"]==kind and cache.needs_measurement(j)]
        if not jobs:
            continue
        def measure(subset, kind=kind):
            if kind=="archive":
                remap=[j for j in subset if j["tool"]=="micall-remap"]
                others=[j for j in subset if j["tool"]!="micall-remap"]
                selected=archive
                if versions is not None and remap:
                    pin=versions.latest()
                    if pin is not None and remap[0]["token"] not in archive.extended:
                        candidate=versions.archive(archive,pin)
                        if remap[0]["token"] in candidate.extended:
                            selected=candidate
                if selected is archive:
                    measure_archive(archive,cache,subset)
                else:
                    if others:
                        measure_archive(archive,cache,others)
                    measure_archive(selected,cache,remap)
            else:
                measure_px(archive,root,sibling,cache,subset)
        try:
            measure(jobs)
        except (ValueError,OSError,KeyError,TypeError,RuntimeError):
            # One unavailable historical artifact must not block the other
            # independently authenticated tools of the same case.
            for j in jobs:
                if not cache.needs_measurement(j):
                    continue
                try:
                    measure([j])
                except (ValueError,OSError,KeyError,TypeError,RuntimeError) as exc:
                    result.append((j["token"],"unavailable",type(exc).__name__))
        for j in jobs:
            if cache.get(kind,j["token"]) is not None:
                result.append((j["token"],"verified",None))
    return result


def grouped(cache,attempted):
    groups=defaultdict(list)
    for j in cache.jobs():
        if j["token"] not in attempted and cache.needs_measurement(j):
            groups[(j["cohort"],j["alias"])].append(j)
    return list(groups.values())


QUEUE_POLL_SECONDS = 10
RETRY_SECONDS = 300


def wait_for_queue(cache,revision,retry_at,stopping=lambda:False):
    """Wake on a new queue or shutdown without retrying unavailable arms early."""
    while not stopping() and cache.queue_revision()==revision:
        remaining=retry_at-time.monotonic()
        if remaining<=0:
            return
        time.sleep(min(QUEUE_POLL_SECONDS,remaining))


def queue_progress(cache,jobs):
    states=sorted((job["token"],cache.needs_measurement(job)) for job in jobs)
    pending=sum(needed for _,needed in states)
    identity=hashlib.sha256(json.dumps(states,separators=(",",":")).encode()).hexdigest()
    return dict(queued=len(jobs),pending_compute=pending,
                cached_awaiting_publication=len(jobs)-pending,queue_state_sha256=identity)


def run(options,cache_root,px_root,sibling_path,sibling_pin,workers,*,once=False,limit=None,
        versions_dir=None,stopping=lambda:False):
    require(1<=workers<=4,"read metric workers must be bounded")
    require(bool(sibling_path)==bool(sibling_pin),"sibling registry requires path and digest")
    cache=Cache(cache_root)
    for p in (*options.values(),px_root):
        if isinstance(p,Path) and p.is_dir():
            require(not cache.root.is_relative_to(p.resolve()),"cache must be outside source roots")
    attempted=set()
    retry_at=time.monotonic()+RETRY_SECONDS
    completed=0
    with ProcessPoolExecutor(max_workers=workers,initializer=initialize,
            initargs=(options,cache.root,px_root,sibling_path,sibling_pin,versions_dir)) as pool:
        while not stopping():
            if time.monotonic()>=retry_at:
                attempted.clear()
                retry_at=time.monotonic()+RETRY_SECONDS
            revision=cache.queue_revision()
            groups=grouped(cache,attempted)
            if not groups:
                print("READ_METRICS_QUEUE_IDLE",len(attempted),flush=True)
                print("READ_METRICS_QUEUE_PROGRESS",
                      json.dumps(queue_progress(cache,cache.jobs()),sort_keys=True),flush=True)
                if once:
                    return
                wait_for_queue(cache,revision,retry_at,stopping)
                continue
            if stopping():
                break
            batch=groups[:workers]
            if limit is not None:
                batch=batch[:limit-completed]
                if not batch:
                    return
            futures={pool.submit(process_group,g):g for g in batch}
            for future in as_completed(futures):
                group=futures[future]
                for token,status,reason in future.result():
                    print("READ_METRICS",token,status,reason or "",flush=True)
                attempted.update(j["token"] for j in group)
                completed+=1


def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="action",required=True)
    schedule=sub.add_parser("schedule")
    schedule.add_argument("--site",type=Path,required=True)
    schedule.add_argument("--cache",type=Path,required=True)
    worker=sub.add_parser("run")
    core.arguments(worker)
    worker.add_argument("--cache",type=Path,required=True)
    worker.add_argument("--px-root",type=Path,required=True)
    worker.add_argument("--sibling-registry",type=Path)
    worker.add_argument("--sibling-sha256")
    worker.add_argument("--workers",type=int,default=2)
    worker.add_argument("--registry-versions",type=Path)
    worker.add_argument("--once",action="store_true")
    worker.add_argument("--limit",type=int)
    a=vars(p.parse_args())
    if a.pop("action")=="schedule":
        progress={}
        jobs=jobs_from_site(a["site"],progress=progress)
        cache=Cache(a["cache"])
        cache.queue(jobs)
        print("READ_METRICS_SCHEDULED",len(jobs),flush=True)
        print("READ_METRICS_PUBLICATION_PROGRESS",
              json.dumps({**progress,**queue_progress(cache,jobs)},sort_keys=True),flush=True)
    else:
        keys=("cache","px_root","sibling_registry","sibling_sha256","workers","once","limit")
        cache,root,sibling,pin,workers,once,limit=(a.pop(k) for k in keys)
        versions=a.pop("registry_versions")
        # s6 sends SIGTERM to the supervisor process, not its pool children.
        # Finish current computations and exit the pool context to release
        # every inherited descriptor, including the external flock.
        stopping=False
        def stop(_signum,_frame):
            nonlocal stopping
            stopping=True
        previous=signal.signal(signal.SIGTERM,stop)
        try:
            run(a,cache,root,sibling,pin,workers,once=once,limit=limit,
                versions_dir=versions,stopping=lambda:stopping)
        finally:
            signal.signal(signal.SIGTERM,previous)


if __name__=="__main__":
    main()
