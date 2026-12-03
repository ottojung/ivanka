"""Lossless, proof-bound maintenance of final non-scored PX tables.

A terminal non-infrastructure failure cannot be retried by the ordinary
scheduler. Retain its receipts, logs, consensus and contigs unchanged. Only
allowlisted, unstitched diagnostic tables in the exact sealed output directory
are eligible. Shared worker locking matches post-core parallel retirement;
the receipt, released lease, and exact container absence must all be proven.
Never compress live or ambiguous attempts or change scientific outcomes.
"""
import argparse
import hashlib
import json
import logging
from pathlib import Path

from benchmarks import compressed_tables as codec
from benchmarks.retained_artifacts import _load_sealed_evidence
from fail_closed_guard import resource_pool
from fail_closed_guard.errors import GuardExceeded
from . import px_attempt_retention as proof
from . import px_cohort_scheduler as sched
from .px_retention import _arm_from_receipt, _observed_dead, arm_output_dir

TABLES = frozenset(t for t in codec.COMPRESSIBLE_TABLES
                   if t.startswith("unstitched_"))
SCHEMA = "ivanka.px.failure-diagnostic-archive.v1"
SUCCESS_SCHEMA = "ivanka.px.success-diagnostic-archive.v1"
MIN_BYTES = 1024**2
REFUSALS = (OSError, ValueError, RuntimeError, KeyError, TypeError, codec.TableError, GuardExceeded)


def digest(path):
    return sched.sha256_file(path)


def bind(root, receipt_path, reports, leases, dead):
    """Read and bind immutable receipt, output seal and released launcher."""
    record = proof._read(receipt_path)
    arm = _arm_from_receipt(record)
    if (receipt_path != sched.receipt_path(root, arm)
            or sched.verify_receipt(root, arm) != record
            or record.get("outcome") != "failure"
            or record.get("failure_reason") in sched.INFRASTRUCTURE_FAILURE_REASONS
            or record.get("failure_reason") not in sched.FAILURE_REASONS):
        raise ValueError("not an exact final non-infrastructure failure")
    key = "px:" + sched.receipt_id(arm)
    claim = resource_pool._path(root, key)
    if claim.exists() or claim.is_symlink():
        raise ValueError("target has an outstanding resource claim")
    output = arm_output_dir(root, arm)
    if output.resolve() != output or not output.is_dir():
        raise ValueError("unsafe output directory")
    if (output / "scratch").exists() or (output / "scratch").is_symlink():
        raise ValueError("scratch has not been retired")
    seal = output / "terminal_evidence.json"
    cid, binding = proof._bound_report(root, record, reports, leases, allow_rss_stop=True)
    source = {"receipt": digest(receipt_path),
              "launcher_log": record["runner_receipt_sha256"],
              "launcher_container_id": cid}
    evidence = _load_sealed_evidence(seal, source)
    if (evidence.get("failure") != record
            or evidence.get("launcher_container_id") != cid
            or "metrics" in evidence or not dead(root, cid)):
        raise ValueError("terminal failure seal or dead-container proof differs")
    return output, {"receipt": source["receipt"], "seal": digest(seal),
                    "cid": cid, **binding}


def archive_one(path, *, recheck, allowed=TABLES):
    """Verify complete logical readback and actual shrink before unlinking."""
    if (path.name not in allowed or path.name not in codec.COMPRESSIBLE_TABLES
            or path.resolve() != path or not path.is_file()):
        raise ValueError("not a regular allowlisted diagnostic")
    plain_bytes = path.stat().st_blocks * 512
    frame, meta = (path.with_name(path.name + suffix)
                   for suffix in (codec.ZST_SUFFIX, codec.META_SUFFIX))
    # A crash after installing the frame and proof but before removing the
    # original is recoverable only when both regular variants read back
    # identically. A partial pair is ambiguous and remains untouched.
    for variant in (frame, meta):
        if variant.is_symlink() or (variant.exists() and not variant.is_file()):
            raise ValueError("unsafe compression variant")
    if frame.exists() != meta.exists():
        raise ValueError("incomplete compression pair requires separate review")
    original = codec.logical_digest(path)
    codec.compress_table(path, keep_plain=True)
    if codec.logical_digest(path) != original:
        raise ValueError("compressed logical bytes differ")
    pair_bytes = frame.stat().st_blocks * 512 + meta.stat().st_blocks * 512
    recheck()
    if pair_bytes >= plain_bytes:
        # Both copies verified, so only discard the redundant new pair.
        frame.unlink()
        meta.unlink()
        return {"name": path.name, "bytes_saved": 0, "state": "no_gain"}
    codec.compress_table(path, keep_plain=False)
    if path.exists() or codec.logical_digest(path) != original:
        raise ValueError("post-install logical readback differs")
    return {"name": path.name, "bytes_saved": plain_bytes-pair_bytes,
            "original_sha256": original[0], "original_size": original[1],
            "compressed_sha256": digest(frame), "proof_sha256": digest(meta),
            "state": "archived"}


def run(root, names, *, apply=False, emit=print, dead=_observed_dead, success=False):
    root = Path(root).resolve()
    if len(names) != len(set(names)) or not names:
        raise ValueError("explicit unique receipt names required")
    # The coordinator acquires the same per-arm lock before the shared barrier.
    # This excludes finalizers as well as dispatch. No lock is held across
    # unrelated arms except the dedicated maintenance-writer lock.
    locks = root / "state" / "parallel-arm-locks"
    if locks.resolve() != locks or not locks.is_dir():
        raise ValueError("missing or unsafe parallel arm lock directory")
    with resource_pool.locked(root / ".failure-diagnostic-archive.lock",
                              blocking=False):
        for name in names:
            if Path(name).name != name or not name.endswith(".json"):
                raise ValueError("explicit canonical receipt filename required")
            receipt_path = root / "receipts" / name
            key = "px:" + receipt_path.stem
            arm_lock = locks / (hashlib.sha256(key.encode()).hexdigest() + ".lock")
            with resource_pool.locked(arm_lock, blocking=False):
                with resource_pool.locked(root / ".global-worker.lock",
                                          shared=True, blocking=False):
                    archive_receipt(root, receipt_path, apply=apply, emit=emit, dead=dead, success=success)


def candidates(output):
    return sorted(p for p in output.iterdir()
                  if p.name in TABLES and p.is_file()
                  and not p.is_symlink()
                  and p.stat().st_blocks*512 >= MIN_BYTES)


def archive_receipt(root, receipt_path, *, apply, emit, dead, success=False):
    # Caller owns both the per-arm lock and shared worker barrier.
    binder = bind
    if success:
        from .px_success_diagnostic_archive import bind as binder
    output, identity = binder(root, receipt_path, proof._reports(root),
                            proof._leases(root), dead)
    tables = candidates(output)
    if success:
        tables = [p for p in tables if p.name not in identity["scored_outputs"]]

    def recheck():
        # Fresh identity and absence after compression, before unlink.
        if binder(root, receipt_path, proof._reports(root), proof._leases(root), dead) != (output, identity):
            raise ValueError("terminal evidence changed during compression")

    for path in tables:
        entry = {"schema": SUCCESS_SCHEMA if success else SCHEMA, "receipt": receipt_path.name,
                 "identity": identity, "name": path.name,
                 "allocated_before": path.stat().st_blocks*512}
        emit(json.dumps({**entry, "state": "planned"}, sort_keys=True))
        if apply:
            emit(json.dumps({**entry, **archive_one(path, recheck=recheck)},
                            sort_keys=True))


def after_parallel_terminal(root, arm):
    """Best-effort maintenance; caller owns the exact arm lock and barrier.

    Run only after the guarded launcher returned and published its receipt.
    Bind independently before touching any file. A deferred archival is not
    an execution failure, and never changes the terminal receipt.
    """
    root = Path(root).resolve()
    try:
        receipt = sched.verify_receipt(root, arm)
        if (not receipt or receipt.get("outcome") != "failure"
                or receipt.get("failure_reason") in sched.INFRASTRUCTURE_FAILURE_REASONS):
            return
        output = arm_output_dir(root, arm)
        if output.resolve() != output or not output.is_dir() or not candidates(output):
            return
        archive_receipt(root, sched.receipt_path(root, arm), apply=True,
                        emit=lambda line: logging.info("PX failure archive %s", line),
                        dead=_observed_dead)
    except REFUSALS as exc:
        # Never let post-terminal compression refusal alter the measured
        # outcome or stop unrelated workers. The explicit maintenance CLI
        # can recheck a later safe boundary using the preserved original.
        logging.warning("PX failure archive deferred %s: %s", sched.receipt_id(arm), exc)


def sweep(root, *, limit=4, apply=False, emit=print, dead=_observed_dead, success=False):
    """Discover likely terminal failures, then use the same proof-bound CLI.

    Discovery is advisory and read-only; it is never authority to remove
    bytes. Refusals are isolated per case so an ambiguous historical arm
    cannot starve other eligible arms. Bound the number of admitted cases.
    """
    root = Path(root).resolve()
    if type(limit) is not int or limit < 1:
        raise ValueError("positive sweep limit required")
    receipts = root / "receipts"
    outputs = root / "outputs"
    if any(p.resolve() != p or not p.is_dir() for p in (receipts, outputs)):
        raise ValueError("unsafe sweep directory")
    shortlist = []
    for path in sorted(receipts.glob("*.json")):
        if path.name == "index.json":
            continue
        try:
            record = proof._read(path)
            if success:
                if record.get("outcome") != "success":
                    continue
            elif (record.get("outcome") != "failure"
                    or record.get("failure_reason") in sched.INFRASTRUCTURE_FAILURE_REASONS
                    or record.get("failure_reason") not in sched.FAILURE_REASONS):
                continue
            arm = _arm_from_receipt(record)
            output = arm_output_dir(root, arm)
            if (path != sched.receipt_path(root, arm) or output.parent != outputs
                    or output.resolve() != output or not output.is_dir()):
                raise ValueError("unsafe canonical failure directory")
            size = sum(p.stat().st_blocks*512 for p in candidates(output))
            if size:
                shortlist.append((size, path.name))
        except REFUSALS as exc:
            emit(json.dumps({"schema": SUCCESS_SCHEMA if success else SCHEMA, "receipt": path.name,
                             "state": "discovery_refused", "reason": str(exc)}, sort_keys=True))
    admitted = 0
    refused = 0
    for _, name in sorted(shortlist, key=lambda row: (-row[0], row[1])):
        if admitted >= limit:
            break
        planned = False

        def report(line):
            nonlocal planned
            planned |= json.loads(line).get("state") == "planned"
            emit(line)
        try:
            run(root, [name], apply=apply, emit=report, dead=dead, success=success)
        except REFUSALS as exc:
            refused += 1
            emit(json.dumps({"schema": SUCCESS_SCHEMA if success else SCHEMA, "receipt": name,
                             "state": "refused", "reason": str(exc)}, sort_keys=True))
        finally:
            # Bound even a partial archive that hit an I/O or proof refusal
            # after starting; no work began for an arm refused at binding.
            admitted += int(planned)
    summary = {"schema": SUCCESS_SCHEMA if success else SCHEMA, "state": "sweep_summary", "apply": apply,
               "candidates": len(shortlist), "admitted": admitted, "refused": refused}
    emit(json.dumps(summary, sort_keys=True))
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument("--receipt", action="append")
    selection.add_argument("--sweep", action="store_true")
    parser.add_argument("--limit", type=int, default=4)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--success", action="store_true", help="only verified successful arms")
    args = parser.parse_args()
    emit = lambda line: print(line, flush=True)
    if args.sweep:
        sweep(args.root, limit=args.limit, apply=args.apply, emit=emit, success=args.success)
    else:
        run(args.root, args.receipt, apply=args.apply, emit=emit, success=args.success)


if __name__ == "__main__":
    main()
