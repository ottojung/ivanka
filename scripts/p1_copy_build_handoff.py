#!/usr/bin/env python3
"""Durable, bounded maintenance handoff for one exact guarded COPY build.

A restarted controller may resume ONLY a cleanly interrupted prelaunch wait,
with the original deadline and no evidence of any reservation or build lease.
No automatic recovery of a stale claim, STOP, container or build attempt.
"""
import argparse
import json
import math
import os
from pathlib import Path
import signal
import sys
import tempfile
import time

BASE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(BASE), str(BASE/"benchmarks")]
from benchmarks.assembler_bench import build_drain_claim as claims  # noqa: E402
from benchmarks.fail_closed_guard import copy_overlay as co, heartbeat, lease, resource_pool, terminal  # noqa: E402
from benchmarks.fail_closed_guard.errors import GuardExceeded  # noqa: E402
from benchmarks.expanded import p1_bounded_pilot_runner as r  # noqa: E402

SCHEMA = "ivanka.p1.copy-build-handoff.v1"
RESUMABLE = ("waiting", "interrupted_prelaunch")
FINAL = ("complete", "failed", "drain_timeout", "blocked")


def require(value, message):
    if not value:
        raise ValueError(message)


def present(path):
    return path.exists() or path.is_symlink()


def state_write(path, row):
    require(not path.is_symlink(), "state symlink")
    fd, name = tempfile.mkstemp(prefix=".handoff-", dir=path.parent)
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(row, f, sort_keys=True)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(name, path)
        resource_pool._sync(path.parent)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def state_load(path, pin, seconds, *, now=time.time):
    if not present(path):
        row = {"schema":SCHEMA, "plan_sha256":pin, "status":"waiting",
               "drain_seconds":seconds, "created":now(), "qualification_claim":False}
        row["expires_utc"] = row["created"] + seconds
        resource_pool._create(path,row)
        return row
    require(path.is_file() and not path.is_symlink(), "invalid state file")
    row = json.loads(path.read_bytes())
    require(row["schema"] == SCHEMA and row["plan_sha256"] == pin
            and row["drain_seconds"] == seconds and row["qualification_claim"] is False
            and all(type(row[k]) in (int,float) and math.isfinite(row[k])
                    for k in ("created","expires_utc"))
            and row["expires_utc"] == row["created"] + seconds,
            "existing handoff state identity differs")
    return row


def transition(path, row, status, **details):
    row.update(status=status, updated_utc=time.time(), **details)
    state_write(path, row)
    print(json.dumps(row, sort_keys=True), flush=True)


def no_reservation(root, owner):
    """Check the complete journal; never retry an actual build or reservation."""
    return (owner not in lease.latest(lease.events(root))
            and not any(x["owner"] == owner for x in terminal.records(root))
            and not present(root/"STOP") and not present(root/claims.CLAIM))


def claim(root, pin, expiry):
    """Serialize new maintenance admission with the same resource-pool lock."""
    with resource_pool.locked(root/".resource-pool.lock"):
        owner = "copy-" + pin[:16]
        require(no_reservation(root,owner), "prelaunch boundary or reservation unavailable")
        identity = heartbeat.identity(os.getpid())
        doc = {"schema":claims.SCHEMA, "owner":owner, "pid":os.getpid(),
               "created":time.time(), "expires_utc":expiry, "plan_sha256":pin,
               "boot_id":Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
               "controller":identity}
        require(0 < expiry-doc["created"] <= claims.MAX_DRAIN+1, "drain deadline expired")
        resource_pool._create(root/claims.CLAIM,doc)
        proof = claims.read_claim(root)
        require(proof[0] == doc, "claim proof differs")
        return proof


def remove_claim(root, proof):
    with resource_pool.locked(root/".resource-pool.lock"):
        if not present(root/claims.CLAIM):
            return
        require(claims.read_claim(root) == proof, "claim identity drift")
        (root/claims.CLAIM).unlink()
        resource_pool._sync(root)


def idle(root):
    try:
        with resource_pool.locked(root/".global-worker.lock", blocking=False):
            return (not any(e.get("state") not in lease.CLOSED
                        for e in lease.latest(lease.events(root)).values())
                    and not any(resource_pool._directory(root).iterdir()))
    except GuardExceeded as exc:
        if exc.reason != "lock_unavailable":
            raise
        return False


LOCK_WAIT_SECONDS = 120  # a runner holds the lock shared for moments only


def run_when_unlocked(build, expiry, *, clock=time.time, sleep=time.sleep,
                      patience=LOCK_WAIT_SECONDS):
    """Start the build once the shared worker lock is free.

    copy_overlay.run takes .global-worker.lock exclusively and without
    waiting, before it does anything else. Campaign runners waiting at their
    pregrant hold take that lock shared for a moment at a time, even while the
    drain claim refuses them a slot, so one such moment makes the build fail
    with EAGAIN although the pool is idle. That failure, raised at the lock and before
    anything else, leaves nothing behind, so only it is tried again, each
    second, for up to LOCK_WAIT_SECONDS (never past the handoff's deadline);
    any other error is final."""
    limit, tries = min(expiry, clock() + patience), 0
    while True:
        tries += 1
        try:
            return build()
        except BlockingIOError as exc:
            if not _at_lock_entry(exc):
                raise
            if clock() + 1 >= limit:
                raise BlockingIOError(exc.errno, "worker lock still held after %d tries" % tries) from exc
            sleep(1)


def _at_lock_entry(exc):
    """Whether the error came from taking the worker lock, before the build
    did anything: only then is trying again safe."""
    inner, tb = None, exc.__traceback__
    while tb is not None:
        if tb.tb_frame.f_code.co_filename == co.__file__:
            inner = tb.tb_frame.f_code
        tb = tb.tb_next
    return inner is co.shared_lock.__wrapped__.__code__


def drain(root, proof, expiry, *, clock=time.time, monotonic=time.monotonic,
          sleep=time.sleep, probe=idle):
    deadline = monotonic() + max(0, expiry-clock())
    while clock() < expiry and monotonic() < deadline:
        require(not present(root/"STOP") and claims.read_claim(root) == proof,
                "prelaunch ownership drift")
        if probe(root):
            return True
        sleep(min(5, max(0, deadline-monotonic())))
    return False


def execute(root, plan, pin, source, out, seconds):
    state_path = out/"handoff-state.json"
    result_path = out/"returned-result.json"
    owner = "copy-" + pin[:16]
    with resource_pool.locked(out/"handoff.lock", blocking=False):
        row = state_load(state_path,pin,seconds)
        if row["status"] in FINAL:
            return row
        if (row["status"] not in RESUMABLE or present(result_path)
                or present(out/"build-reservation.json") or not no_reservation(root,owner)):
            transition(state_path,row,"blocked",reason="existing reservation, claim or execution evidence")
            return row
        if time.time() >= row["expires_utc"]:
            transition(state_path,row,"drain_timeout")
            return row
        proof = None
        reservation = None
        result = None
        result_saved = False
        try:
            proof = claim(root,pin,row["expires_utc"])
            transition(state_path,row,"waiting",claim_sha256=proof[1])
            if not drain(root,proof,row["expires_utc"]):
                transition(state_path,row,"drain_timeout")
                return row
            # The claim prevents new pool admissions while the existing
            # terminal reservation takes the established exclusive lock.
            require(time.time() < row["expires_utc"] and claims.read_claim(root) == proof
                    and not present(root/"STOP"), "prelaunch boundary changed")
            reservation = terminal.arm(root,owner)
            resource_pool._create(out/"build-reservation.json",reservation)
            transition(state_path,row,"reserved",nonce=reservation["nonce"])
            remove_claim(root,proof)
            proof = None
            result = run_when_unlocked(lambda: co.run(
                root,plan,expected_base=r.PARENT_IMAGE,expected_commit=source,
                graphroot=r.SHARED_PX_BOUNDARY["graphroot"],env=dict(os.environ)),
                row["expires_utc"])
            resource_pool._create(result_path,result)
            result_saved = True
        except InterruptedError:
            # Only a clean prelaunch signal permits resumption.
            transition(state_path,row,"interrupted_prelaunch" if reservation is None else "failed",
                       reason="operator_or_service_signal")
        except Exception as exc:
            transition(state_path,row,"failed",reason=type(exc).__name__,detail=str(exc)[:300])
        finally:
            if proof is not None:
                remove_claim(root,proof)
            if reservation is not None:
                ok = result_saved and result["status"] == "completed"
                terminal.terminal(root,reservation["nonce"],"success" if ok else "failure",
                                  reason=None if ok else "guarded_build_failed")
                try:
                    terminal.consume(root,reservation["nonce"])
                except GuardExceeded as exc:
                    if exc.reason not in terminal.DEFERRED:
                        raise
                    print("EXACT_STOP_CONSUMPTION_DEFERRED",exc.reason,flush=True)
                if result_saved:
                    transition(state_path,row,"complete" if ok else "failed",
                               result_sha256=r.sha256(result_path),build_status=result["status"])
        return row


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--plan",type=Path,required=True)
    p.add_argument("--plan-sha256",required=True)
    p.add_argument("--source",required=True)
    p.add_argument("--root",type=Path,default=Path(r.SHARED_PX_BOUNDARY["worker_root"]))
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--drain-seconds",type=int,default=2700)
    p.add_argument("--armed",action="store_true")
    a=p.parse_args()
    require(a.plan.is_file() and not a.plan.is_symlink()
            and 1 <= a.drain_seconds <= claims.MAX_DRAIN
            and a.out.is_absolute() and a.out.resolve() == a.out and a.out.is_dir(),
            "invalid plan, bounded deadline or output directory")
    plan=json.loads(a.plan.read_bytes())
    require(co.plan_digest(plan) == a.plan_sha256, "COPY plan digest differs")
    co.validate_plan(plan,expected_base=r.PARENT_IMAGE,expected_commit=a.source,
                     expected_graphroot=r.SHARED_PX_BOUNDARY["graphroot"],root=a.root)
    if not a.armed:
        print("COPY_HANDOFF_PREPARED_ONLY",a.plan_sha256,flush=True)
        return 0
    def stop(sig, frame):
        raise InterruptedError("service signal")
    signal.signal(signal.SIGTERM,stop)
    signal.signal(signal.SIGINT,stop)
    result=execute(a.root,plan,a.plan_sha256,a.source,a.out,a.drain_seconds)
    return 0 if result["status"] == "complete" else 2


if __name__ == "__main__":
    raise SystemExit(main())
