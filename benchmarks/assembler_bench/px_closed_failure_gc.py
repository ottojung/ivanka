"""Retire unsealed failed PX scratch using exact receipt and closed ownership.

The archive directory is retained as a retry marker; no receipt, launcher
log, scientific success, or sealed dependency is rewritten. A retry starts
from the original input pair, not from a failed assembly's scratch tree.
"""
import os
from pathlib import Path
import re
import shutil

from . import px_cohort_scheduler as sched, px_attempt_retention as attempts

NAME = re.compile(r"([a-z0-9-]+)-(PX-[RH][0-9]{3})(?:\.attempt-([0-9]{3}))?\Z")


def identity(folder, root):
    match = NAME.fullmatch(folder.name)
    if not match or folder.resolve() != folder:
        raise ValueError("not an exact PX execution")
    tool, alias, number = match.groups()
    if tool == "unicycler" and alias == "PX-H192":
        raise ValueError("legacy H192 input-correction witness")
    if folder.parent != root / "outputs" / ("attempts" if number else ""):
        raise ValueError("not a PX execution namespace")
    return f"{tool}-{'physical' if alias.startswith('PX-R') else 'synthetic'}-{alias}", number


def retire_failure(folder, store, *, apply=False):
    """Prefer exact historical proof; otherwise reconcile unowned scratch.

    Never switch strategies after an apply has started.
    """
    from .px_unowned_failure_gc import retire
    try:
        result = closed_failure(folder, store, apply=False)
    except (ValueError, OSError, RuntimeError, KeyError, TypeError) as exc:
        try:
            return retire(folder, store, apply=apply)
        except sched.MissingRetryHistory:
            from .px_unbound_archive_gc import retire as retire_unbound
            return retire_unbound(folder, store, apply=apply)
        except (ValueError, OSError, RuntimeError, KeyError, TypeError) as other:
            raise ValueError(f"{exc}; current ownership reconciliation: {other}") from other
    return closed_failure(folder, store, apply=True) if apply and result["status"] == "planned" else result


def closed_failure(folder, store, *, apply=False):
    from benchmarks import clean_run
    from benchmarks.migrate_scratch_archives import _active_fds
    from benchmarks import retained_artifacts as retained
    root = store.root
    ident, number = identity(folder, root)
    with clean_run.arm_lock(root, "px:" + ident):
        if not folder.is_dir() or folder.is_symlink():
            raise ValueError("unsafe attempt directory")
        scratch = folder / "scratch"
        if scratch.is_symlink():
            raise ValueError("unsafe scratch directory")
        if not scratch.exists():
            return {"path": str(folder), "status": "conformant", "planned_bytes": 0}
        if not scratch.is_dir():
            raise ValueError("unsafe scratch directory")
        legacy_seal = folder / attempts.SEAL
        if clean_run.terminal_seals(folder) or any(
                p.name.endswith(("attestation.json", "evidence.json", "deletion.json"))
                for p in folder.iterdir() if p not in (scratch, legacy_seal)):
            raise ValueError("existing sealed dependency needs its own retirement")
        arm = sched.arm_from_receipt(root, ident)
        if arm is None:
            raise ValueError("missing indexed receipt")
        current = sched.verify_receipt(root, arm)
        if current is None:
            raise ValueError("missing verified receipt")
        attempt = int(number) if number else current.get("attempt", 1)
        if number and attempt > current.get("attempt", 1):
            raise ValueError("future attempt")
        if number and attempt < current.get("attempt", 1):
            path = sched.attempt_path(root, arm, attempt)
            prior = sched._verify_receipt_data(clean_run.load(path), arm)
            if prior.get("attempt", 1) != attempt:
                raise ValueError("attempt identity differs")
        else:
            path = sched.receipt_path(root, arm)
            prior = current
        if number and attempt >= sched.MAX_INFRA_ATTEMPTS:
            from . import px_retry_authorization as authz
            if authz.pinned_by_chain(root, arm, attempt):
                raise ValueError("attempt archive is pinned by a later retry grant")
        if prior.get("outcome") != "failure" or prior.get("output_sha256") is not None:
            raise ValueError("not a failed execution without measured output")
        if number is None and clean_run._retry_preserved(root, arm, prior):
            raise ValueError("canonical path may belong to a different attempt")
        # A pending retry archive with a preservation transaction must not be
        # changed until the retry is resolved. A legacy archive with no marker
        # (e.g. Ray R122) is bound by the exact current receipt and closed lease.
        if number and attempt == current.get("attempt", 1):
            canonical = root/"outputs"/folder.name.rsplit(".attempt-", 1)[0]
            if (canonical.exists() and (not canonical.is_dir() or any(canonical.iterdir()))
                    or canonical.is_symlink()
                    or clean_run._retry_marker(root, ident, attempt).exists()):
                raise ValueError("pending retry preservation transaction or ambiguous output")
        if not number and ((root/"results"/(ident+"-results.json")).exists()
                           or (root/"diagnostics"/(ident+".json")).exists()):
            raise ValueError("failed canonical execution has a scored result dependency")
        pin = sched.sha256_file(path)
        legacy_digest = None
        if legacy_seal.exists() or legacy_seal.is_symlink():
            if not number or attempt >= current.get("attempt", 1):
                raise ValueError("disposable archive seal requires superseding receipt")
            doc = clean_run.load(legacy_seal)
            sources = doc.get("source_hashes", {})
            evidence = retained._load_sealed_evidence(legacy_seal, sources)
            if (evidence.get("failure") != prior or sources.get("original_receipt") != pin
                    or sources.get("launcher_log") != prior.get("runner_receipt_sha256")
                    or not isinstance(evidence.get("files"), list)
                    or evidence.get("storage_mode") not in (None, "archive", "delete", "recover")):
                raise ValueError("legacy disposable seal differs from failed attempt")
            for item in evidence["files"]:
                q = folder/item["path"]
                if (not q.is_relative_to(scratch) or q.resolve() != q
                        or not attempts._disposable(q,scratch)):
                    raise ValueError("legacy disposable seal pins unknown path")
                if q.exists() or any(attempts._pair_state(q)[2:]):
                    mode = ("archive" if any(attempts._pair_state(q)[2:]) else "delete")
                    attempts._entry_state(q,item,mode)
            legacy_digest = sched.sha256_file(legacy_seal)
        store.lease_active("")
        if store.reports is None:
            store.reports = attempts._reports(root)
        # First use the original proof. A missing cleanup field can be
        # recovered using two fresh exact-CID probes and a closed lease.
        try:
            cid, proof = attempts._bound_report(root, prior, store.reports,
                store.lease_rows, allow_rss_stop=True, allow_watchdog_terminal=True)
        except ValueError:
            cid, proof = attempts._bound_report(root, prior, store.reports,
                store.lease_rows, allow_rss_stop=True, allow_watchdog_failed=True,
                retry_absence=store.fresh_absent)
        if legacy_digest and sources.get("launcher_container_id", cid) != cid:
            raise ValueError("legacy disposable seal CID differs")
        if legacy_digest and any(sources.get(k) != proof.get(k) for k in
                ("launcher_report", "released_lease") if k in sources):
            raise ValueError("legacy disposable seal ownership differs")
        if store.lease_active(cid) or not store.dead(cid) or _active_fds(folder, os.getpid()):
            raise ValueError("execution still owned or in use")
        # Refuse any unexpected nested evidence record. Only the unsealed
        # scratch tree is removed; all external receipts and logs survive.
        size = count = 0
        device = scratch.stat().st_dev
        for base, dirs, names in os.walk(scratch, followlinks=False):
            for name in dirs + names:
                p = Path(base)/name
                if p.is_symlink():
                    # The removal below is rmtree, which unlinks a symlink
                    # without following it. A scratch-local link is therefore
                    # not evidence and its target is never read, counted or
                    # removed; matching the reviewed unowned path avoids
                    # falling back to a more aggressive cleanup.
                    continue
                if name in ("terminal_evidence.json", "receipt.json",
                            "scratch-archive-attestation.json") or retained.ATTEMPT_SEAL.fullmatch(name):
                    raise ValueError("nested evidence in scratch")
                st = p.stat()
                if st.st_dev != device or not (p.is_file() or p.is_dir()):
                    raise ValueError("foreign mount or special file in scratch")
                if p.is_file():
                    if st.st_nlink == 1:
                        size += st.st_blocks * 512
                    count += 1
        plan = {"path": str(folder), "status": "planned", "planned_bytes": size,
                "planned_files": count, "receipt_sha256": pin, "container_id": cid}
        if not apply:
            return plan
        if (sched.sha256_file(path) != pin or sched.verify_receipt(root, arm) != current
                or store.lease_active(cid) or not store.dead(cid)
                or _active_fds(folder, os.getpid())):
            raise ValueError("ownership or receipt changed")
        if legacy_digest:
            if sched.sha256_file(legacy_seal) != legacy_digest:
                raise ValueError("legacy disposable seal changed")
            # Keep the old seal immutable, but explicitly retire its optional
            # restoration payload. Intent 022 rejects default scratch archives.
            from benchmarks.fail_closed_guard import resource_pool
            directory = root/"state"/"closed-failure-retirements"
            directory.mkdir(exist_ok=True)
            if directory.resolve() != directory:
                raise ValueError("unsafe retirement ledger")
            marker = directory/(folder.name+".json")
            record = {"schema": "ivanka.px.closed-failure-retirement.v1",
                      "receipt_sha256": pin, "container_id": cid,
                      "disposable_seal_sha256": legacy_digest,
                      "disposition": "delete-regenerable-scratch"}
            if marker.exists() or marker.is_symlink():
                if clean_run.load(marker) != record:
                    raise ValueError("retirement ledger conflict")
            else:
                resource_pool._create(marker,record)
        if proof.get("retry_absence_check") and not store.fresh_absent(cid):
            raise ValueError("fresh absence changed")
        # No new evidence is fabricated; the exact receipt and launcher log
        # remain authoritative. Do not remove the archive itself: existing
        # scheduler retry bookkeeping uses its presence.
        shutil.rmtree(scratch)
        return {**plan, "status": "cleaned", "removed_unlisted_allocated_bytes": size}
