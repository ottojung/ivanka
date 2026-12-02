"""Lossless, proof-bound maintenance of final non-scored PX failure tables.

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
from . import px_attempt_retention as proof
from . import px_cohort_scheduler as sched
from .px_retention import _arm_from_receipt, _observed_dead, arm_output_dir

TABLES = frozenset(t for t in codec.COMPRESSIBLE_TABLES
                   if t.startswith("unstitched_"))
SCHEMA = "ivanka.px.failure-diagnostic-archive.v1"
MIN_BYTES = 1024**2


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


def archive_one(path, *, recheck):
    """Verify complete logical readback and actual shrink before unlinking."""
    if path.name not in TABLES or path.resolve() != path or not path.is_file():
        raise ValueError("not a regular allowlisted unstitched diagnostic")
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


def run(root, names, *, apply=False, emit=print, dead=_observed_dead):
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
                    archive_receipt(root, receipt_path, apply=apply, emit=emit, dead=dead)


def candidates(output):
    return sorted(p for p in output.iterdir()
                  if p.name in TABLES and p.is_file()
                  and not p.is_symlink()
                  and p.stat().st_blocks*512 >= MIN_BYTES)


def archive_receipt(root, receipt_path, *, apply, emit, dead):
    # Caller owns both the per-arm lock and shared worker barrier.
    output, identity = bind(root, receipt_path, proof._reports(root),
                            proof._leases(root), dead)
    tables = candidates(output)

    def recheck():
        # Fresh identity and absence after compression, before unlink.
        if bind(root, receipt_path, proof._reports(root), proof._leases(root), dead) != (output, identity):
            raise ValueError("terminal evidence changed during compression")

    for path in tables:
        entry = {"schema": SCHEMA, "receipt": receipt_path.name,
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
    except (OSError, ValueError, RuntimeError, KeyError, TypeError, codec.TableError) as exc:
        # Never let post-terminal compression refusal alter the measured
        # outcome or stop unrelated workers. The explicit maintenance CLI
        # can recheck a later safe boundary using the preserved original.
        logging.warning("PX failure archive deferred %s: %s", sched.receipt_id(arm), exc)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--receipt", action="append", required=True)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    run(args.root, args.receipt, apply=args.apply,
        emit=lambda line: print(line, flush=True))


if __name__ == "__main__":
    main()
