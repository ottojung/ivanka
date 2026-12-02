"""Lossless archive of the remap preliminary table after exact terminal proof.

Only the verified canonical measured attempt can be modified. The final
consensus, logs, receipts and sealed score remain plain and immutable. Both
the per-arm lock and shared worker barrier must cover the entire operation.
"""
import argparse
import hashlib
import json
import logging
from pathlib import Path

from benchmarks.retained_artifacts import _load_sealed_evidence
from fail_closed_guard import lease, resource_pool
from . import px_cohort_scheduler as sched, px_retention as retention
from .px_failure_diagnostic_archive import archive_one, REFUSALS, MIN_BYTES

TABLES = frozenset(("prelim.csv",))
SCHEMA = "ivanka.remap.preliminary-archive.v1"


def bind(root, arm, *, dead):
    """Return exact sealed attempt and immutable identity, or refuse."""
    receipt = sched.verify_remap_receipt(root, arm)
    if not receipt or receipt.get("status") != "measured":
        raise ValueError("not a canonical measured remap receipt")
    final = Path(receipt["outputs"]["final_max_path_retained"])
    attempt = final.parent
    if final.name != "conseq.csv":
        raise ValueError("invalid final consensus path")
    cid = retention._remap_terminal_cid(root, arm, attempt, receipt)
    if cid is None:
        raise ValueError("remap attempt lacks terminal CID proof")
    claim = resource_pool._path(root, "px:" + sched.receipt_id(arm))
    if claim.exists() or claim.is_symlink():
        raise ValueError("outstanding remap resource claim")
    latest = lease.latest(lease.events(root))
    matches = [r for r in latest.values() if r.get("cid") == cid]
    if (len(matches) != 1 or matches[0].get("state") != "released"
            or matches[0].get("proof") != receipt["guard_receipt"]["teardown"]):
        raise ValueError("remap released lease differs from terminal proof")
    binding = retention._remap_terminal_evidence(root, arm, attempt, receipt,
                                                  cid, dead=dead)
    if binding is None:
        raise ValueError("remap terminal source evidence is incomplete")
    sources, evidence = binding
    seal = attempt / "terminal_evidence.json"
    if (attempt / "scratch").exists() or (attempt / "scratch").is_symlink():
        raise ValueError("remap scratch has not been retired")
    if _load_sealed_evidence(seal, sources).get("metrics") != evidence["metrics"]:
        raise ValueError("remap terminal seal differs from final evidence")
    lease_sha = hashlib.sha256(json.dumps(matches[0], sort_keys=True,
                              separators=(",", ":")).encode()).hexdigest()
    return attempt, {**sources, "seal":sched.sha256_file(seal),
                     "released_lease":lease_sha}


def archive_arm(root, arm, *, apply, emit, dead):
    """Caller owns per-arm lock and shared worker barrier."""
    attempt, identity = bind(root, arm, dead=dead)
    path = attempt / "prelim.csv"
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise ValueError("unsafe preliminary table")
    if not path.is_file() or path.stat().st_blocks*512 < MIN_BYTES:
        return
    def recheck():
        if bind(root, arm, dead=dead) != (attempt, identity):
            raise ValueError("remap proof changed during compression")
    row = {"schema":SCHEMA, "alias":arm["alias"], "identity":identity,
           "name":path.name, "allocated_before":path.stat().st_blocks*512}
    emit(json.dumps({**row,"state":"planned"},sort_keys=True))
    if apply:
        emit(json.dumps({**row,**archive_one(path,recheck=recheck,allowed=TABLES)},
                        sort_keys=True))


def after_parallel_terminal(root, arm):
    """Best-effort archival after slot release, under the existing arm lock."""
    root = Path(root).resolve()
    try:
        receipt = sched.verify_remap_receipt(root, arm)
        if receipt and receipt.get("status") == "measured":
            archive_arm(root, arm, apply=True,
                        emit=lambda line:logging.info("PX remap archive %s",line),
                        dead=retention._observed_dead)
    except REFUSALS as exc:
        logging.warning("PX remap archive deferred %s: %s",arm["alias"],exc)


def sweep(root, arms, *, limit=8, apply=False, emit=print, dead=None):
    """Discover likely savings, then rebind and independently lock each arm."""
    root = Path(root).resolve()
    if dead is None:
        dead = retention._observed_dead
    if type(limit) is not int or limit < 1:
        raise ValueError("positive limit required")
    locks = root/"state/parallel-arm-locks"
    if locks.resolve() != locks or not locks.is_dir():
        raise ValueError("unsafe per-arm lock directory")
    shortlist = []
    for arm in arms:
        try:
            receipt = sched.verify_remap_receipt(root,arm)
            if not receipt or receipt.get("status") != "measured":
                continue
            final = Path(receipt["outputs"]["final_max_path_retained"])
            path = final.parent/"prelim.csv"
            if (final.parent.parent != root/"remap/attempts"
                    or path.resolve() != path or not path.is_file()):
                continue
            size = path.stat().st_blocks*512
            if size >= MIN_BYTES:
                shortlist.append((size,arm["alias"],arm))
        except REFUSALS:
            continue
    admitted = refused = 0
    for _,alias,arm in sorted(shortlist,key=lambda row:(-row[0],row[1])):
        if admitted >= limit:
            break
        lock = locks/(hashlib.sha256(("px:"+sched.receipt_id(arm)).encode()).hexdigest()+".lock")
        try:
            with resource_pool.locked(lock,blocking=False):
                with resource_pool.locked(root/".global-worker.lock",shared=True,blocking=False):
                    archive_arm(root,arm,apply=apply,emit=emit,dead=dead)
            admitted += 1
        except REFUSALS as exc:
            refused += 1
            emit(json.dumps({"schema":SCHEMA,"alias":alias,"state":"refused",
                             "reason":str(exc)},sort_keys=True))
    emit(json.dumps({"schema":SCHEMA,"state":"sweep_summary","apply":apply,
                     "candidates":len(shortlist),"admitted":admitted,"refused":refused},
                    sort_keys=True))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--limit",type=int,default=8)
    p.add_argument("--apply",action="store_true")
    args=p.parse_args()
    from .px_execution import load_cohort
    source=load_cohort()
    arms,_=sched.remap_candidates(args.root,source.validate(collect_hashes=True),source)
    sweep(args.root,arms,limit=args.limit,apply=args.apply)


if __name__ == "__main__":
    main()
