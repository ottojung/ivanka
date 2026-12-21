"""Retire only known intermediates of an unbound earlier failed attempt.

This is not receipt recovery: the missing history remains missing and no
final or proof is adopted or invented. A fresh absence proof and immutable
retirement ledger are required before deletion.

The ledger is later readable by ``px_missing_history`` as one bounded piece
of retry-chain evidence: a preserved next attempt that still hashes to the
recorded canonical digest proves the absent attempt had no counted outcome.
It never becomes a measurement, and a record that disagrees with live bytes
leaves the ordinary missing-history refusal in place.
"""
import hashlib
import json
import os
import shutil

from . import px_cohort_scheduler as sched
from .px_closed_failure_gc import identity
from .px_closed_remap_gc import _absent

INTERMEDIATES = frozenset({
    "g2p.csv", "g2p_aligned.csv", "g2p_summary.csv", "merge_lengths.csv",
    "merged_contigs.csv", "read_entropy.csv", "read_summary.csv",
})


def retire(folder, store, *, apply=False):
    from benchmarks import clean_run as c
    from benchmarks.fail_closed_guard import resource_pool
    from benchmarks.migrate_scratch_archives import _active_fds

    root = store.root
    ident, number = identity(folder, root)
    if number is None:
        raise ValueError("not an earlier archive")
    attempt = int(number)
    with c.arm_lock(root, "px:" + ident):
        scratch = folder / "scratch"
        if not scratch.is_dir() or scratch.is_symlink() or set(folder.iterdir()) != {scratch}:
            raise ValueError("not a scratch-only unbound archive")
        arm = sched.arm_from_receipt(root, ident)
        if arm is None:
            raise ValueError("no indexed canonical receipt")
        canonical = sched.receipt_path(root, arm)
        missing = sched.attempt_path(root, arm, attempt)
        def failure():
            # Validate the current immutable receipt and index, but do not
            # bypass missing-history checks for publication or scheduler use.
            with sched.receipt_transaction(root):
                blob = canonical.read_bytes()
                digest = hashlib.sha256(blob).hexdigest()
                if sched._load_index(root).get(ident) != digest:
                    raise ValueError("canonical index differs")
                row = sched._verify_receipt_data(json.loads(blob), arm)
                if row["outcome"] != "failure" or row.get("output_sha256") is not None or row.get("attempt", 1) <= attempt:
                    raise ValueError("no later unmeasured canonical failure")
                try:
                    sched._verify_retry_history(root, arm, row)
                except sched.MissingRetryHistory as exc:
                    if exc.attempt != attempt or missing.exists() or missing.is_symlink():
                        raise ValueError("different missing attempt")
                else:
                    raise ValueError("not a missing-history archive")
                if ((root/"results"/(ident+"-results.json")).exists()
                        or (root/"diagnostics"/(ident+".json")).exists()
                        or c._retry_marker(root, ident, attempt).exists()):
                    raise ValueError("independent result or preservation dependency")
                return digest
        def idle():
            store.lease_active("")
            return (not _active_fds(folder, os.getpid()) and _absent(folder, None, store)
                    and not any(str(folder) in json.dumps(row)
                        and row.get("state") not in ("released","reconciled")
                        for row in store.latest.values()))
        pin = failure()
        if not idle():
            raise ValueError("unbound archive still owned")
        def inventory():
            files, size = {}, 0
            for path in sorted(scratch.iterdir()):
                if (path.name not in INTERMEDIATES or path.is_symlink()
                        or not path.is_file() or path.stat().st_dev != scratch.stat().st_dev):
                    raise ValueError("archive contains more than known intermediate tables")
                files[path.name] = sched.sha256_file(path)
                st = path.stat()
                if st.st_nlink == 1:
                    size += st.st_blocks * 512
            return files, size
        files,size = inventory()
        result={"path":str(folder),"status":"planned","planned_files":len(files),"planned_bytes":size}
        if not apply:
            return result
        if failure()!=pin or not idle() or inventory()[0]!=files:
            raise ValueError("unbound archive changed")
        ledger=root/"state"/"missing-history-retirements"
        ledger.mkdir(exist_ok=True)
        if ledger.resolve()!=ledger:
            raise ValueError("unsafe retirement ledger")
        marker=ledger/(folder.name+".json")
        record={"schema":"ivanka.px.unbound-intermediates-retirement.v1",
                "archive":str(folder.relative_to(root)), "missing_receipt":str(missing.relative_to(root)),
                "canonical_receipt_sha256":pin,"files":files,
                "disposition":"delete-unscored-intermediate-tables"}
        if marker.exists() or marker.is_symlink():
            previous=c.load(marker)
            if (any(previous.get(k)!=v for k,v in record.items() if k!="files")
                    or any(previous.get("files",{}).get(n)!=h for n,h in files.items())):
                raise ValueError("missing-history retirement record differs")
        else:
            resource_pool._create(marker,record)
        shutil.rmtree(scratch)
        return {**result,"status":"cleaned","removed_unlisted_allocated_bytes":size}
