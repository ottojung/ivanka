"""Losslessly archive allowlisted scratch in explicitly pinned historical pilots.

This does not launch work, retire scientific files, change qualification, or
modify the original receipt. Each completed case must verify independently.
"""
import argparse
import json
import hashlib
import os
from pathlib import Path

from benchmarks.assembler_bench import px_attempt_retention as r
from benchmarks.compressed_tables import TableError
from benchmarks.assembler_bench.px_retention import _observed_dead
from benchmarks.fail_closed_guard import lease, resource_pool
from benchmarks.fail_closed_guard.errors import GuardExceeded
from benchmarks.migrate_scratch_archives import _active_fds
from benchmarks.retained_artifacts import seal_terminal_evidence, _load_sealed_evidence
from .p1_synthetic_readback import verify_row
from .p1_synthetic_cohort import terminal_cid
from .p1_full464_controller import DEFAULT_DATA, PINS

SEAL = "historical_scratch_archive.json"


def archive(batch, root, data, manifest_pin, ledger_pin, *, apply=False,
            dead=_observed_dead):
    batch, root, data = map(Path, (batch, root, data))
    if any(p.resolve() != p or not p.is_dir() for p in (batch, root, data)):
        raise ValueError("unsafe input directory")
    manifest_path, ledger_path = batch/"prepared_manifest.json", batch/"results.jsonl"
    if r._sha(manifest_path) != manifest_pin or r._sha(ledger_path) != ledger_pin:
        raise ValueError("batch pin differs")
    m = r._read(manifest_path)
    summary = r._read(batch/"summary.json")
    rows = [json.loads(line) for line in ledger_path.read_text().splitlines() if line.strip()]
    names = [row["case_id"] for row in rows]
    if (not names or len(names) != len(set(names)) or names != m["explicit_case_list"][:len(names)]
            or summary["cases_completed"] != names or summary["prepared_manifest_sha256"] != manifest_pin
            or summary["spawned"] is not True or m["paths"]["evidence_root"] != str(batch)
            or m["paths"]["lease_root"] != str(root) or m["truth_used_at_assembly_time"] is not False
            or r._sha(data/"cohort.json") != PINS["cohort.json"]):
        raise ValueError("historical terminal batch identity differs")
    cohort = {c["id"]:c["sha256"] for c in r._read(data/"cohort.json")["cases"]}
    barrier = r._regular(root/".global-worker.lock")
    identity = barrier.stat()
    for row in rows:
        name = row["case_id"]
        folder = batch/name
        if folder.resolve() != folder or name not in cohort:
            raise ValueError("unsafe or unknown case")
        if row["result"]["status"] != "success":
            yield {"case":name,"skipped":"not a successful terminal"}
            continue
        try:
            lock = root/"state"/"parallel-arm-locks"/(hashlib.sha256(
                ("historical-scratch:"+str(folder)).encode()).hexdigest()+".lock")
            if lock.parent.resolve()!=lock.parent or not lock.parent.is_dir():
                raise ValueError("unsafe archive lock directory")
            with resource_pool.locked(lock,blocking=False), resource_pool.locked(barrier,shared=True,blocking=False):
                if not os.path.samestat(identity,r._regular(barrier).stat()):
                    raise ValueError("worker barrier changed")
                if _active_fds(folder,os.getpid()) is not None:
                    raise ValueError("historical output in use")
                cid = terminal_cid(row)
                ident = row["guard"]["lease"]
                def prove(ident=ident, cid=cid, folder=folder, row=row):
                    latest = lease.latest(lease.events(root)).get(ident,{})
                    if (latest.get("state") not in lease.CLOSED or latest.get("cid") != cid
                            or not dead(root,cid)
                            or _active_fds(folder,os.getpid()) is not None
                            or r._sha(ledger_path) != ledger_pin or r._sha(manifest_path) != manifest_pin
                            or r._read(folder/"case.json") != row):
                        raise ValueError("historical terminal ownership not proven")
                prove()
                verify_row(batch,row,m["candidate_source_commit"],m["candidate_image"],data,cohort[name])
                source = {"manifest":manifest_pin,"ledger":ledger_pin,
                          "case":r._sha(folder/"case.json"),"cid":cid}
                candidates = r._candidates(folder)
                result = {"case":name,"allocated_bytes":sum(a for _,_,a in candidates),"reclaimed_bytes":0}
                if apply:
                    seal = folder/SEAL
                    if not seal.exists() and not seal.is_symlink():
                        files = [{"path":str(p.relative_to(folder)),"sha256":r._sha(p),
                                  "bytes":size,"allocated":alloc} for p,size,alloc in candidates]
                        seal_terminal_evidence(folder,{"candidate":row,"files":files,
                            "metrics":{"outputs":{"conseq.csv":{"sha256":row["result"]["final_dominant"]["conseq_csv_sha256"]}}}},source,name=SEAL)
                    doc = _load_sealed_evidence(seal,source)
                    if doc["candidate"] != row:
                        raise ValueError("archive receipt differs")
                    planned = {}
                    for item in doc["files"]:
                        p = folder/item["path"]
                        if (p.resolve()!=p or not p.is_relative_to(folder/"scratch")
                                or not r._disposable(p,folder/"scratch") or r._variant(p) or p in planned):
                            raise ValueError("unsafe sealed path")
                        planned[p]=item
                    if not {p for p,_,_ in candidates} <= planned.keys():
                        raise ValueError("unsealed scratch appeared")
                    states=r._verify_all(folder,planned,r.ARCHIVE_MODE)
                    for p,item in sorted(planned.items()):
                        if states[p]=="archived":
                            continue
                        prove()
                        result["reclaimed_bytes"] += r._archive_one(p,item,root)
                    r._verify_all(folder,planned,r.ARCHIVE_MODE)
                    verify_row(batch,row,m["candidate_source_commit"],m["candidate_image"],data,cohort[name])
            yield result
        except (OSError,ValueError,RuntimeError,KeyError,TypeError,TableError,GuardExceeded) as exc:
            yield {"case":name,"refused":str(exc)}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--batch",type=Path,required=True)
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--data",type=Path,default=Path(DEFAULT_DATA))
    p.add_argument("--manifest-sha256",required=True)
    p.add_argument("--ledger-sha256",required=True)
    p.add_argument("--apply",action="store_true")
    args=p.parse_args()
    for row in archive(args.batch,args.root,args.data,args.manifest_sha256,args.ledger_sha256,apply=args.apply):
        print(json.dumps(row,sort_keys=True),flush=True)


if __name__=="__main__":
    main()
