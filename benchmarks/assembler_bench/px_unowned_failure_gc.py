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
from .px_unscored_table_gc import _scientific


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
        # A completed MiCall process can emit tables before its watchdog
        # receipt fails. These exact generated outputs are not independent
        # evidence when neither the failure nor its publication pins them.
        # Reject any other root file, in particular unknown proof records.
        generated_files=set("cascade.csv concordance_seed.csv conseq_region.csv failed_align.csv failed_read.csv g2p.csv g2p_summary.csv merge_lengths.csv mutations.csv nuc_mutations.csv resistance.csv resistance_consensus.csv resistance_fail.csv unstitched_cascade.csv".split())
        generated_dirs={"coverage_maps","merge_lengths","resistance_reports"}
        extra=[]
        for item in folder.iterdir():
            if item==scratch:continue
            if item.name=="timing.json" and item.is_file() and not item.is_symlink():continue
            if (item.is_symlink() or not (
                    item.is_file() and (_scientific(item.name) or item.name in generated_files)
                    or item.is_dir() and item.name in generated_dirs)):
                raise ValueError("orphan contains independent root artifacts")
            extra.append(item)
        from benchmarks import retained_artifacts as retained
        retained.deletion_plan(folder)  # reject any dataset/campaign boundary
        # All extra files must remain stable across the second absence probe.
        extra_pins={}
        for item in extra:
            paths=[item] if item.is_file() else list(item.rglob("*"))
            for q in paths:
                if q.is_symlink() or q.stat().st_dev!=scratch.stat().st_dev or not (q.is_file() or q.is_dir()):
                    raise ValueError("unsafe orphan root artifact")
                if q.name.endswith(".json") or q.name.endswith(".sha256") and not _scientific(q.name):
                    raise ValueError("orphan contains independent nested evidence")
                if q.is_file():extra_pins[str(q.relative_to(folder))]=sched.sha256_file(q)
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
        for rel in extra_pins:
            st=(folder/rel).stat()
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
                "planned_bytes":size,"generated_root_files":extra_pins}
        key=hashlib.sha256(json.dumps(record,sort_keys=True).encode()).hexdigest()
        marker=directory/(key+".json")
        if marker.exists() or marker.is_symlink():
            if c.load(marker)!=record:raise ValueError("retirement ledger conflict")
        else:resource_pool._create(marker,record)
        if any(sched.sha256_file(folder/rel)!=pin for rel,pin in extra_pins.items()):
            raise ValueError("orphan root artifact changed")
        for item in extra:
            if item.is_dir():shutil.rmtree(item)
            else:item.unlink()
        shutil.rmtree(scratch)
        return {**row,"status":"cleaned","removed_unlisted_allocated_bytes":size}
