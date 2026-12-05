"""Observe bounded prelaunch COPY drains; recover only exact dead claims.

This is not a lease, STOP, watchdog or container recovery mechanism.
Unrecognized/legacy claims are reported but never removed. The recovery
command requires explicit operator approval of the exact file digest, a
same-boot, same-PID-namespace dead or reused controller, an expired deadline,
no STOP, and no exclusive build lease.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat
import time

from benchmarks.fail_closed_guard import lease, proc, resource_pool

SCHEMA = "ivanka.prelaunch-build-drain.v1"
CLAIM = "P1_BOUNDARY_CLAIM"
SHA = re.compile(r"[0-9a-f]{64}")
BOOT = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
MAX_DRAIN = 3000
FIELDS = {"schema", "owner", "pid", "created", "expires_utc", "plan_sha256",
          "boot_id", "controller"}


def require(value, reason):
    if not value:
        raise ValueError(reason)


def identity(st):
    return (st.st_dev, st.st_ino, st.st_ctime_ns, st.st_size)


def read_claim(root):
    path = Path(root) / CLAIM
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_size <= 8192
                and stat.S_IMODE(before.st_mode) == 0o600 and before.st_uid == os.getuid(),
                "not a small regular claim")
        raw = stream.read(8193)
        after = os.fstat(stream.fileno())
    require(identity(before) == identity(after) == identity(path.lstat())
            and len(raw) == before.st_size, "claim changed while reading")
    doc = json.loads(raw)
    require(isinstance(doc, dict) and set(doc) == FIELDS and doc["schema"] == SCHEMA,
            "unrecognized claim schema")
    pid, controller = doc["pid"], doc["controller"]
    require(type(pid) is int and pid > 1 and isinstance(controller, dict)
            and set(controller) == {"pid", "fingerprint", "cmdline_sha"}
            and controller["pid"] == pid and type(controller["pid"]) is int,
            "claim controller identity differs")
    fingerprint = controller["fingerprint"]
    require(isinstance(fingerprint, list) and len(fingerprint) == 2
            and all(type(i) is int and i > 0 for i in fingerprint)
            and isinstance(controller["cmdline_sha"], str)
            and SHA.fullmatch(controller["cmdline_sha"]), "invalid controller fingerprint")
    pin = doc["plan_sha256"]
    require(isinstance(pin, str) and SHA.fullmatch(pin)
            and doc["owner"] == "copy-" + pin[:16]
            and isinstance(doc["boot_id"], str) and BOOT.fullmatch(doc["boot_id"]),
            "invalid plan, owner or boot identity")
    created, expiry = doc["created"], doc["expires_utc"]
    require(all(type(t) in (int, float) and math.isfinite(t) for t in (created, expiry))
            and 0 < expiry - created <= MAX_DRAIN + 1, "invalid drain deadline")
    return doc, hashlib.sha256(raw).hexdigest(), identity(before)


def controller_state(doc, *, proc_root=Path("/proc"), kill=os.kill):
    """No signal except signal zero. A changed cmdline alone proves nothing."""
    proc_root = Path(proc_root)
    try:
        boot = (proc_root/"sys/kernel/random/boot_id").read_text().strip()
        namespace = (proc_root/"self/ns/pid").stat().st_ino
        start, pidns = doc["controller"]["fingerprint"]
        if boot != doc["boot_id"] or namespace != pidns:
            return "unknown_namespace"
        pid = doc["pid"]
        try:
            kill(pid, 0)
        except ProcessLookupError:
            return "absent"
        except PermissionError:
            return "unknown_permission"
        entry = proc_root/str(pid)
        state, _, _, current_start = proc._stat(entry)
        if (entry/"ns/pid").stat().st_ino != pidns:
            return "unknown_namespace"
        if current_start > start:
            return "reused_pid"
        if current_start != start:
            return "unknown_starttime"
        # Z/X is not enough for recovery if the PID still exists; wait for
        # reaping or a proven later kernel starttime.
        if state in proc.EXIT_STATES:
            return "exited_not_reaped"
        return "live"
    except (OSError, ValueError, IndexError, KeyError):
        return "unknown_identity"


def observe(root, now, *, state=controller_state):
    root = Path(root)
    stop = root/"STOP"
    stop_present = stop.exists() or stop.is_symlink()
    try:
        doc, digest, _ = read_claim(root)
    except FileNotFoundError:
        return {"status": "stop_present" if stop_present else "clear"}
    except (OSError, ValueError, TypeError, KeyError) as exc:
        return {"status": "unverified_claim", "error": type(exc).__name__,
                "stop_present": stop_present}
    owner_state = state(doc)
    expired = now >= doc["expires_utc"]
    return {"status": "expired_claim" if expired else "bounded_drain",
            "owner": doc["owner"], "claim_sha256": digest,
            "controller_state": owner_state, "created": doc["created"],
            "expires_utc": doc["expires_utc"], "stop_present": stop_present,
            "age_seconds": max(0, int(now-doc["created"])),
            "remaining_seconds": max(0, int(doc["expires_utc"]-now))}


def recover(root, expected_sha, *, now=None, state=controller_state):
    """Retire only a pinned, expired prelaunch barrier whose owner is gone."""
    root = Path(root)
    now = time.time() if now is None else now
    require(isinstance(expected_sha, str) and SHA.fullmatch(expected_sha),
            "exact claim SHA-256 required")
    with resource_pool.locked(root/".resource-pool.lock"):
        doc, digest, instance = read_claim(root)
        require(digest == expected_sha, "claim digest differs")
        require(now >= doc["expires_utc"], "claim not expired")
        require(state(doc) in ("absent", "reused_pid"), "owner not proven dead")
        stop = root/"STOP"
        require(not stop.exists() and not stop.is_symlink(), "STOP present")
        active = [e for e in lease.latest(lease.events(root)).values()
                  if e.get("state") not in lease.CLOSED]
        require(not any(e.get("mode") in ("copy_overlay", "build") for e in active),
                "exclusive build lease active")
        # Unknown modes are not safe either. Ordinary pilot leases retain
        # their exact ownership and may continue naturally.
        require(all(e.get("mode") == "pilot" for e in active),
                "unknown active lease")
        path = root/CLAIM
        require(read_claim(root) == (doc, digest, instance), "claim instance drift")
        audit = root/"state"/"prelaunch-drain-recovery"
        require(not audit.parent.is_symlink() and not audit.is_symlink(), "recovery audit directory is a symlink")
        audit.mkdir(parents=True, exist_ok=True)
        record = {"schema": "ivanka.prelaunch-build-drain-recovery.v1",
                  "claim": doc, "claim_sha256": digest, "instance": instance,
                  "owner_state": state(doc), "at_utc": now,
                  "qualification_claim": False, "action": "remove_prelaunch_only"}
        require(record["owner_state"] in ("absent", "reused_pid"), "owner identity drift")
        resource_pool._create(audit/(digest+".intent.json"), record)
        require(read_claim(root) == (doc, digest, instance)
                and not stop.exists() and not stop.is_symlink(), "claim or STOP drift")
        path.unlink()
        resource_pool._sync(root)
        resource_pool._create(audit/(digest+".removed.json"), record)
        return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--check", action="store_true")
    modes.add_argument("--recover-sha256")
    parser.add_argument("--operator-confirm", action="store_true")
    args = parser.parse_args()
    if args.check:
        result = observe(args.root, time.time())
    else:
        require(args.operator_confirm, "explicit operator confirmation required")
        result = recover(args.root, args.recover_sha256)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
