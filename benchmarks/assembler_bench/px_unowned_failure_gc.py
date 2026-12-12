"""Reconcile abandoned PX output whose exact historical CID is unavailable.

Current inactivity is proved under the same arm/barrier lock as dispatch:
no resource claim, two fresh dedicated-store mount inventories, and no
process references. Only unscored, unsealed failure scratch is eligible.
No historical container identity or outcome is inferred from this proof.
"""
import json
import os
from pathlib import Path
import shutil
import stat

from . import px_cohort_scheduler as sched
from .px_closed_failure_gc import identity
from .px_closed_remap_gc import _absent


def retire(folder, store, *, apply=False):
    from benchmarks import clean_run as c
    from benchmarks.fail_closed_guard import resource_pool
    from benchmarks.migrate_scratch_archives import _active_fds
    root=store.root
    ident,number=identity(folder,root)
    with c.arm_lock(root,"px:"+ident):
        scratch=folder/"scratch"
        if scratch.is_symlink():raise ValueError("unsafe scratch")
        if not scratch.is_dir():
            return {"path":str(folder),"status":"conformant","planned_bytes":0}
        if c.terminal_seals(folder) or any(
                p.name.endswith(("attestation.json","evidence.json","deletion.json"))
                for p in folder.iterdir() if p!=scratch):
            raise ValueError("output has its own immutable dependency")
        arm=sched.arm_from_receipt(root,ident)
        current=sched.verify_receipt(root,arm) if arm else None
        if current is None:raise ValueError("no indexed canonical receipt")
        if number:
            attempt=int(number)
            if attempt>current.get("attempt",1):raise ValueError("future attempt")
            path=(sched.attempt_path(root,arm,attempt)
                  if attempt<current.get("attempt",1) else sched.receipt_path(root,arm))
            prior=sched._verify_receipt_data(c.load(path),arm)
            if prior.get("attempt",1)!=attempt:raise ValueError("attempt identity differs")
        else:
            path=sched.receipt_path(root,arm)
            prior=current
        if prior.get("outcome")!="failure" or prior.get("output_sha256") is not None:
            raise ValueError("not an unmeasured failure")
        if not number:
            if ((root/"results"/(ident+"-results.json")).exists()
                    or (root/"diagnostics"/(ident+".json")).exists()):
                raise ValueError("canonical failure has a measurement dependency")
        elif current.get("outcome")=="success":
            final=root/"outputs"/folder.name.rsplit(".attempt-",1)[0]/sched.MAX_ARTIFACT
            if final.resolve()!=final or not final.is_file() or sched.sha256_file(final)!=current["output_sha256"]:
                raise ValueError("superseding output differs")
        # Refuse unknown root files. They may be a receipt or external
        # publication source; reconcile them independently, not by suffix.
        if any(p!=scratch for p in folder.iterdir()):
            raise ValueError("orphan contains independent root artifacts")
        def idle():
            if _active_fds(folder,os.getpid()) or not _absent(folder,None,store):
                return False
            store.lease_active("")
            return not any(str(folder) in json.dumps(row)
                           and row.get("state") not in ("released","reconciled")
                           for row in store.latest.values())
        if not idle():raise ValueError("current ownership not closed")
        pin=sched.sha256_file(path)
        size=count=0
        dev=scratch.stat().st_dev
        for base,dirs,files in os.walk(scratch,followlinks=False):
            for n in dirs+files:
                p=Path(base)/n; st=p.lstat()
                if n in ("receipt.json","terminal_evidence.json","scratch-archive-attestation.json") or n.startswith("terminal_evidence.attempt-"):
                    raise ValueError("nested evidence")
                if stat.S_ISLNK(st.st_mode):
                    # Unlink the link itself; never traverse its target.
                    continue
                if st.st_dev!=dev or not (stat.S_ISREG(st.st_mode) or stat.S_ISDIR(st.st_mode)):
                    raise ValueError("foreign filesystem or special file")
                if stat.S_ISREG(st.st_mode):
                    count+=1
                    if st.st_nlink==1:size+=st.st_blocks*512
        row={"path":str(folder),"status":"planned","planned_bytes":size,"planned_files":count}
        if not apply:return row
        if sched.sha256_file(path)!=pin or sched.verify_receipt(root,arm)!=current or not idle():
            raise ValueError("receipt or ownership changed")
        directory=root/"state"/"unowned-failure-retirements"
        directory.mkdir(exist_ok=True)
        if directory.resolve()!=directory:raise ValueError("unsafe retirement ledger")
        # Content-address each cleanup event. A later failed retry can
        # recreate this path; never reuse an old receipt as ownership proof.
        import hashlib
        record={"schema":"ivanka.px.unowned-failure-retirement.v1",
                "path":str(folder),"receipt_sha256":pin,
                "canonical_sha256":sched.sha256_file(sched.receipt_path(root,arm)),
                "scratch_inode":scratch.stat().st_ino,
                "scratch_mtime_ns":scratch.stat().st_mtime_ns,
                "method":"locked-current-mount-and-process-absence",
                "planned_bytes":size}
        key=hashlib.sha256(json.dumps(record,sort_keys=True).encode()).hexdigest()
        marker=directory/(key+".json")
        if marker.exists() or marker.is_symlink():
            if c.load(marker)!=record:raise ValueError("retirement ledger conflict")
        else:resource_pool._create(marker,record)
        shutil.rmtree(scratch)
        return {**row,"status":"cleaned","removed_unlisted_allocated_bytes":size}
