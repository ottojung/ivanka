"""Delete unmeasured, unpinned final tables retained by older PX failure runs."""
import os
from pathlib import Path

from . import px_cohort_scheduler as sched
from benchmarks.retention_policy import SCIENTIFIC, CODECS


def _scientific(name):
    return name in SCIENTIFIC or any(name.endswith(s) and name[:-len(s)] in SCIENTIFIC for s in CODECS)


def retire(folder, store, *, apply=False):
    from benchmarks import clean_run as c, retained_artifacts as r
    from benchmarks.fail_closed_guard import resource_pool
    from benchmarks.migrate_scratch_archives import _active_fds
    from .px_closed_failure_gc import identity
    root=store.root
    ident,number=identity(folder,root)
    if number:raise ValueError("not a canonical failed run")
    with c.arm_lock(root,"px:"+ident):
        if (folder/"scratch").exists() or (folder/"scratch").is_symlink():
            raise ValueError("scratch still present")
        arm=sched.arm_from_receipt(root,ident)
        receipt=sched.verify_receipt(root,arm) if arm else None
        if (not receipt or receipt["outcome"]!="failure" or receipt.get("output_sha256") is not None
                or (root/"results"/(ident+"-results.json")).exists()
                or (root/"diagnostics"/(ident+".json")).exists()):
            raise ValueError("failure has an independent measurement dependency")
        evidence,sources,cid,key,seal=c.sealed_binding_with_seal(folder,store)
        if (evidence.get("failure")!=receipt or "metrics" in evidence
                or "files" in evidence or key!="px:"+ident
                or c._retry_preserved(root,arm,receipt)
                or (folder/"scratch-archive-attestation.json").exists()):
            raise ValueError("failure seal is not receipt-only evidence")
        if any(p != seal for p in c.terminal_seals(folder)):
            raise ValueError("another terminal seal may pin the scientific output")
        # The native manifest and source-bound files remain intact. No
        # scientific tables were scored or pinned by this failure seal.
        if store.lease_active(cid) or not store.dead(cid) or _active_fds(folder,os.getpid()):
            raise ValueError("failure ownership not closed")
        files=[p for p in folder.iterdir() if _scientific(p.name)
               and p.name not in sources and p.name not in evidence.get("native_outputs",{})]
        if any(p.resolve()!=p or not p.is_file() for p in files):
            raise ValueError("unsafe failed scientific artifact")
        if not files:return {"path":str(folder),"status":"conformant","planned_bytes":0}
        pins={p.name:sched.sha256_file(p) for p in files}
        size=sum(p.stat().st_blocks*512 for p in files if p.stat().st_nlink==1)
        row={"path":str(folder),"status":"planned","planned_files":len(files),"planned_bytes":size}
        if not apply:return row
        directory=root/"state"/"unscored-table-retirements"
        directory.mkdir(exist_ok=True)
        if directory.resolve()!=directory:raise ValueError("unsafe retirement ledger")
        marker=directory/(ident+".json")
        record={"schema":"ivanka.px.unscored-table-retirement.v1",
                "receipt_sha256":sched.sha256_file(sched.receipt_path(root,arm)),
                "seal_sha256":sched.sha256_file(seal),"files":pins}
        if marker.exists() or marker.is_symlink():
            old=c.load(marker)
            if (old.get("schema")!=record["schema"]
                    or old.get("receipt_sha256")!=record["receipt_sha256"]
                    or old.get("seal_sha256")!=record["seal_sha256"]
                    or any(old.get("files",{}).get(n)!=h for n,h in pins.items())):
                raise ValueError("unscored retirement ledger conflicts")
        else:resource_pool._create(marker,record)
        if (sched.verify_receipt(root,arm)!=receipt
                or sched.sha256_file(seal)!=record["seal_sha256"]
                or store.lease_active(cid) or not store.dead(cid) or _active_fds(folder,os.getpid())):
            raise ValueError("failure evidence or ownership changed")
        for p in files:
            if sched.sha256_file(p)!=pins[p.name]:raise ValueError("unscored table changed")
        for p in files:p.unlink()
        return {**row,"status":"cleaned","removed_unlisted_allocated_bytes":size}
