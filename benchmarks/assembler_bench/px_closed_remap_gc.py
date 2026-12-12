"""Retire superseded failed/interrupted remap scratch without inventing a CID.

A later verified measured receipt, the exact earlier run plan and expired
authorization, and fresh absence of the named container AND its bind mount
under the per-arm lock are required. The original execution records survive.
"""
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import time

from . import px_cohort_scheduler as sched, remap_runner as remap


def _absent(folder, name, store):
    env = {k:v for k,v in os.environ.items() if not k.startswith("CONTAINERS_")}
    env["CONTAINERS_STORAGE_CONF"] = str(store.root/"storage.conf")
    ids = store._fresh_listing()  # verifies graph root
    for cid in ids:
        info = json.loads(subprocess.check_output(
            ["podman","inspect",cid], env=env, text=True))
        if len(info)!=1 or info[0].get("Id") != cid:
            raise ValueError("ambiguous container inspection")
        item = info[0]
        if item.get("Name","").lstrip("/") == name:
            return False
        mounts = item.get("Mounts")
        if not isinstance(mounts, list):
            raise ValueError("missing container mount inventory")
        for mount in mounts:
            source = mount.get("Source")
            if not isinstance(source, str) or not source.startswith("/"):
                raise ValueError("unknown container mount source")
            source = str(Path(source).resolve())
            if source and (Path(source).is_relative_to(folder)
                           or folder.is_relative_to(Path(source))):
                return False
    return True


def retire(folder, store, *, apply=False):
    from benchmarks import clean_run as c
    from benchmarks.migrate_scratch_archives import _active_fds
    from benchmarks.fail_closed_guard import resource_pool
    root=store.root
    if folder.resolve()!=folder or folder.parent!=root/"remap/attempts":
        raise ValueError("unsafe remap attempt path")
    plan=c.load(folder/"plan.json")
    alias=plan.get("alias","")
    run=plan.get("run_id","")
    cohort="physical" if alias.startswith("R") else "synthetic"
    if (not remap.ALIAS.fullmatch(alias) or not remap.RUN_ID.fullmatch(run)
            or plan.get("schema")!=remap.PLAN_SCHEMA
            or not folder.name.startswith(alias+"-") or not folder.name.endswith("-"+run)):
        raise ValueError("remap plan identity differs")
    with c.arm_lock(root,f"px:micall-remap-{cohort}-{alias}"):
        if c.load(folder/"plan.json") != plan:
            raise ValueError("remap plan changed")
        scratch=folder/"scratch"
        if scratch.is_symlink(): raise ValueError("unsafe remap scratch")
        if not scratch.exists(): return {"path":str(folder),"status":"conformant","planned_bytes":0}
        if not scratch.is_dir() or c.terminal_seals(folder):
            raise ValueError("remap scratch has a separate sealed dependency")
        argv=plan["argv"]
        if (not isinstance(argv,list)
                or hashlib.sha256(json.dumps(argv,sort_keys=True).encode()).hexdigest()!=plan["argv_sha256"]
                or argv.count("--name")!=1 or argv.count("--cidfile")!=1
                or str(folder)+":/results:rw" not in argv
                or argv[argv.index("--cidfile")+1]!=str(folder/"cid-exec")):
            raise ValueError("remap argv identity differs")
        name=argv[argv.index("--name")+1]
        auth=c.load(folder/"authorization.json")
        from .remap_pilot_cli import AUTHORIZATION_SCHEMA, AUTHORIZATION_SCOPE
        from .exploratory_runtime import pilot
        if (auth.get("schema")!=AUTHORIZATION_SCHEMA or auth.get("scope")!=AUTHORIZATION_SCOPE
                or auth.get("watchdog_graphroot")!=pilot.STORE
                or auth.get("alias")!=alias or auth.get("run_id")!=run
                or type(auth.get("expires_at_utc")) not in (int,float)
                or not math.isfinite(auth["expires_at_utc"])
                or time.time()<=auth["expires_at_utc"]):
            raise ValueError("remap authorization not expired")
        prior=c.load(folder/"receipt.json")
        if (prior.get("attempt_id")!=plan["attempt_id"]
                or prior.get("argv_sha256")!=plan["argv_sha256"]):
            raise ValueError("remap attempt receipt differs")
        keep = set()
        keep_pins = {}
        if prior.get("schema")==remap.RECEIPT_SCHEMA:
            payload=dict(prior)
            pin=payload.pop("receipt_sha256",None)
            if (pin!=remap.digest(payload) or prior.get("status")!="failed"
                    or prior.get("score") is not None):
                raise ValueError("remap failure has a measured output or invalid receipt")
            outputs=prior.get("outputs",{})
            for k,v in outputs.items():
                if not k.endswith("_sha256") or v is None:
                    continue
                # An old failed receipt can pin a partial final, empty or not.
                # Preserve those exact bytes at their original paths.
                names={"conseq_csv_sha256":"conseq.csv",
                       "conseq_all_csv_sha256":"conseq_all.csv"}
                if k not in names or not isinstance(v,str) or not sched.SHA256.fullmatch(v):
                    raise ValueError("failed remap pins unknown output")
                q=scratch/names[k]
                if sched.sha256_file(attempts_regular(q))!=v:
                    raise ValueError("failed remap partial output differs")
                keep.add(q)
                keep_pins[q]=v
            if keep and outputs.get("final_max_path_retained")!=str(scratch/"conseq.csv"):
                raise ValueError("failed remap final path differs")
            retained=c.load(folder/"retention.json")
            if (retained.get("receipt_sha256")!=sched.sha256_file(folder/"receipt.json")
                    or retained.get("retained") is not True
                    or retained.get("attempt_dir")!=str(folder)
                    or retained.get("missing_logs")!={} or retained.get("log_integrity_failure")!={}):
                raise ValueError("remap retention proof differs")
            for n,h in retained.get("logs",{}).items():
                if Path(n).name!=n or sched.sha256_file(attempts_regular(folder/"logs"/n))!=h:
                    raise ValueError("remap retained log differs")
        elif (prior.get("schema")=="ivanka.guarded-canary.receipt.v1"
              and prior.get("status")=="attempted" and prior.get("case")==alias):
            # A closed interrupted attempt may predate its final receipt.
            # Never treat an attempted marker alone as a terminal outcome.
            if (folder/"execution.json").exists():
                raise ValueError("interrupted remap has conflicting execution record")
        else:
            raise ValueError("not a failed or interrupted remap receipt")
        canonical_path=sched.remap_receipt_path(root,alias)
        canonical=c.load(canonical_path)
        arm={"alias":alias,"cohort":cohort,
             "input_sha256":plan["inputs"]["read_sha256"],
             "manifest_sha256":plan["inputs"]["canonical_manifest_sha256"],
             "image_sha256":plan["image"]["id"],"image_digest":plan["image"]["digest"],
             "source_commit":plan["source"]["commit"]}
        if (sched.verify_remap_receipt_data(canonical,arm)!=canonical
                or canonical.get("status")!="measured" or canonical.get("run_id")==run
                or not sched.SHA256.fullmatch(canonical.get("outputs",{}).get("conseq_csv_sha256") or "")):
            raise ValueError("no verified superseding remap measurement")
        final=Path(canonical["outputs"]["final_max_path_retained"])
        if (not final.is_relative_to(root/"remap/attempts") or final.is_relative_to(folder)
                or final.resolve()!=final or not final.is_file()
                or sched.sha256_file(final)!=canonical["outputs"]["conseq_csv_sha256"]):
            raise ValueError("superseding remap final differs")
        if _active_fds(folder,os.getpid()) or not _absent(folder,name,store):
            raise ValueError("remap attempt still owned")
        # An active lease with this precise attempt mount may precede CID binding.
        store.lease_active("")
        if any(str(folder) in json.dumps(row) and row.get("state") not in ("released","reconciled")
               for row in store.latest.values()):
            raise ValueError("remap lease still active")
        pins={p:sched.sha256_file(p) for p in (folder/"plan.json",folder/"receipt.json",
                                              folder/"authorization.json",canonical_path)}
        size=count=0
        device=scratch.stat().st_dev
        for base,dirs,files in os.walk(scratch,followlinks=False):
            for n in dirs+files:
                p=Path(base)/n
                if p.is_symlink() or p.stat().st_dev!=device or not (p.is_dir() or p.is_file()):
                    raise ValueError("unsafe scratch entry")
                if n in ("receipt.json","terminal_evidence.json","scratch-archive-attestation.json"):
                    raise ValueError("nested evidence")
                if p.is_file() and p not in keep:
                    count+=1
                    if p.stat().st_nlink==1: size+=p.stat().st_blocks*512
        result={"path":str(folder),"status":"planned","planned_files":count,"planned_bytes":size}
        if not count:return {**result,"status":"conformant"}
        if not apply:return result
        if any(sched.sha256_file(p)!=h for p,h in pins.items()) or _active_fds(folder,os.getpid()) or not _absent(folder,name,store):
            raise ValueError("remap ownership or evidence changed")
        if any(sched.sha256_file(attempts_regular(p))!=h for p,h in keep_pins.items()):
            raise ValueError("failed remap partial output changed")
        directory=root/"state"/"closed-remap-retirements"
        directory.mkdir(exist_ok=True)
        if directory.resolve()!=directory:raise ValueError("unsafe retirement ledger")
        marker=directory/(folder.name+".json")
        record={"schema":"ivanka.remap.closed-attempt-retirement.v1",
                "container_name":name,"sources":{str(p):h for p,h in pins.items()},
                "disposition":"delete-regenerable-scratch"}
        if marker.exists() or marker.is_symlink():
            if c.load(marker)!=record:raise ValueError("retirement record conflict")
        else:resource_pool._create(marker,record)
        if keep:
            for base,dirs,files in os.walk(scratch,topdown=False,followlinks=False):
                for n in files:
                    q=Path(base)/n
                    if q not in keep:q.unlink()
                for n in dirs:
                    q=Path(base)/n
                    if not any(q.iterdir()):q.rmdir()
        else:
            shutil.rmtree(scratch)
        return {**result,"status":"cleaned","removed_unlisted_allocated_bytes":size}


def attempts_regular(p):
    if p.resolve()!=p or not p.is_file():
        raise ValueError("unsafe remap log")
    return p
