"""One durable terminal record per unique owner-bound STOP reservation.

The producer arms the exact-owner STOP as before and creates ONE record that
binds a unique nonce to the exact STOP digest. At the case/campaign boundary it
writes the immutable outcome into that SAME record. The consumer - the existing
persistent PX supervisor at a natural loop boundary, or the tracked s6 service
in its STOP-wait branch - uses the existing lease journal and worker lock:
only the CURRENT pointer matters, and an idle STOP whose digest still matches
the current record for that owner is retired with a 0600 backup and one
append-only audit. A stale record can never retire a newer reservation.

Producer integration is currently CLI-only (`arm`/`finish`); callers that own
the reservation boundary invoke those commands, while supervisor/s6 invoke
`consume`. A same-owner legacy STOP with no current terminal record/pointer is
not auto-retired: absence of a terminal outcome is fail-closed and requires the
normal owner-bound cleanup path.

Bounded lifetime. Every reservation records ``expires_at`` (``armed_at`` plus
``--max-seconds``, default ``DEFAULT_MAX_SECONDS`` = 6 hours, bounded to
``MIN_MAX_SECONDS``..``MAX_MAX_SECONDS`` = 60 s..7 days). A producer that needs
longer must finish and arm again. A legacy record without ``expires_at``
expires at ``armed_at + DEFAULT_MAX_SECONDS``; a recorded ``expires_at`` is
never honoured beyond ``armed_at + MAX_MAX_SECONDS``. A producer that dies
without ``finish`` therefore cannot block peers forever: once its reservation
has expired, the consumer completes the SAME record with outcome ``failure``
and reason ``expired_without_outcome`` and retires the STOP through the same
backup + append-only audit path - but only when every other check still holds
under the worker lock (record is the current pointer for that owner, STOP
bytes hash to ``stop_sha256``, no active lease, lock free). An unexpired
unfinished reservation stays exactly as before.

Moved or copied STOP. ``stop_identity`` (dev/inode/ctime) changes when the run
folder is moved or copied to another disk, although nothing about the
reservation did. When the identity differs but the STOP bytes still hash to
``stop_sha256``, the record is the current pointer for that owner and no prior
retirement audit exists for this nonce, the STOP is treated as the same
reservation and the audit carries ``stop_identity_moved: true``. A superseded
record, a digest mismatch, or a different file instance whose nonce was
already retired (a recreated same-owner STOP, the ABA case) still fails
closed.

There is no second scanner, no second scheduler and no new coordination
framework: the advisory worker lock, the durable lease journal and the
owner-bound STOP sentinel are the same ones every other guard path uses.
The parallel campaign launcher also calls ``consume_all`` before it issues a
grant, so a consumer always runs before measurements even when the PX
supervisor is down.
"""
import argparse
import fcntl
import hashlib
import json
import math
import os
import secrets
import time
from pathlib import Path

from . import lease, stop
from .errors import GuardExceeded

SCHEMA = "ivanka.stop.terminal.v1"
AUDIT_EVENT = "stop_terminal_retired"
STOP_NAME = "STOP"
LOCK_NAME = ".global-worker.lock"
DIR = "terminal"
CURRENT = "current.json"
OUTCOMES = ("success", "failure")
NONCE_ALPHABET = frozenset("0123456789abcdef")
# Bounded reservation lifetime (seconds).
DEFAULT_MAX_SECONDS = 6 * 3600
MIN_MAX_SECONDS = 60
MAX_MAX_SECONDS = 7 * 24 * 3600
EXPIRED_REASON = "expired_without_outcome"


def _number(value):
    return (not isinstance(value, bool) and isinstance(value, (int, float))
            and math.isfinite(value))


def _check_max_seconds(max_seconds):
    if not _number(max_seconds) \
            or not MIN_MAX_SECONDS <= max_seconds <= MAX_MAX_SECONDS:
        raise GuardExceeded("lifetime_invalid")
    return max_seconds


def expires_at(record):
    """When an unfinished reservation stops protecting its STOP.

    Legacy records (no ``expires_at``) use the default lifetime; no record
    is honoured beyond the maximum lifetime.
    """
    armed = record["armed_at"]
    recorded = record.get("expires_at")
    if recorded is None:
        recorded = armed + DEFAULT_MAX_SECONDS
    return min(recorded, armed + MAX_MAX_SECONDS)


def expired(record, now=None):
    now = time.time() if now is None else now
    return now >= expires_at(record)


def _canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()


def _dir(root):
    return Path(root) / "state" / DIR


def _path(root, nonce):
    if (not isinstance(nonce, str) or len(nonce) != 32
            or any(char not in NONCE_ALPHABET for char in nonce)):
        raise GuardExceeded("record_invalid")
    return _dir(root) / (nonce + ".json")


def _fsync_dir(path):
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _create(path, data):
    """Create a private file exclusively; no symlink and never overwrite."""
    if path.is_symlink():
        raise GuardExceeded("record_conflict")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def _stop_identity(path):
    """Bind the exact STOP file instance, not just its bytes."""
    st = os.stat(path)
    return {
        "dev": st.st_dev,
        "ino": st.st_ino,
        "ctime_ns": getattr(st, "st_ctime_ns", int(st.st_ctime * 1_000_000_000)),
    }


def _same_stop_identity(record, path):
    identity = record.get("stop_identity")
    if (not isinstance(identity, dict)
            or isinstance(identity.get("dev"), bool)
            or not isinstance(identity.get("dev"), int)
            or isinstance(identity.get("ino"), bool)
            or not isinstance(identity.get("ino"), int)
            or isinstance(identity.get("ctime_ns"), bool)
            or not isinstance(identity.get("ctime_ns"), int)):
        raise GuardExceeded("record_invalid")
    return identity == _stop_identity(path)


def read(root, nonce):
    path = _path(root, nonce)
    if path.is_symlink() or not path.is_file():
        raise GuardExceeded("record_unavailable")
    try:
        record = json.loads(path.read_bytes())
    except (OSError, ValueError, UnicodeDecodeError) as exc:
        raise GuardExceeded("record_unreadable") from exc
    if (not isinstance(record, dict) or record.get("schema") != SCHEMA
            or record.get("nonce") != nonce
            or not isinstance(record.get("owner"), str) or not record["owner"]
            or not isinstance(record.get("stop_sha256"), str)
            or len(record["stop_sha256"]) != 64
            or record.get("outcome") not in (None,) + OUTCOMES
            or isinstance(record.get("armed_at"), bool)
            or not isinstance(record.get("armed_at"), (int, float))):
        raise GuardExceeded("record_invalid")
    identity = record.get("stop_identity")
    if (not isinstance(identity, dict)
            or isinstance(identity.get("dev"), bool)
            or not isinstance(identity.get("dev"), int)
            or isinstance(identity.get("ino"), bool)
            or not isinstance(identity.get("ino"), int)
            or isinstance(identity.get("ctime_ns"), bool)
            or not isinstance(identity.get("ctime_ns"), int)):
        raise GuardExceeded("record_invalid")
    if record["outcome"] == "failure" and not record.get("reason"):
        raise GuardExceeded("record_invalid")
    if "expires_at" in record and (not _number(record["expires_at"])
                                   or record["expires_at"] < record["armed_at"]):
        raise GuardExceeded("record_invalid")
    return record


def records(root):
    """All records, oldest armed first; one or none per active reservation."""
    directory = _dir(root)
    if directory.is_symlink() or not directory.is_dir():
        return []
    return sorted((read(root, path.stem) for path in directory.glob("*.json")
                   if path.name != CURRENT),
                  key=lambda record: record["armed_at"])


def current(root):
    """The single atomic pointer to the current reservation (no history scan)."""
    path = _dir(root) / CURRENT
    if path.is_symlink() or not path.is_file():
        return None
    try:
        data = json.loads(path.read_bytes())
    except (OSError, ValueError, UnicodeDecodeError) as exc:
        raise GuardExceeded("record_unreadable") from exc
    if (not isinstance(data, dict)
            or not isinstance(data.get("nonce"), str)
            or len(data["nonce"]) != 32):
        raise GuardExceeded("record_invalid")
    return data


def arm(root, owner, *, slot=None, stop_path=None,
        max_seconds=DEFAULT_MAX_SECONDS):
    """Producer: arm the owner-bound STOP and publish ONE unique reservation.

    The reservation expires ``max_seconds`` after arming; a producer that
    needs longer must finish and arm again.
    """
    if not isinstance(owner, str) or not owner or "\n" in owner:
        raise GuardExceeded("record_invalid")
    _check_max_seconds(max_seconds)
    path = Path(stop_path) if stop_path is not None else Path(root) / STOP_NAME
    lock = Path(root) / LOCK_NAME
    lock.parent.mkdir(parents=True, exist_ok=True)
    with lock.open("a+") as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        try:
            # Exact-owner STOP bytes stay compatible with every existing
            # parser; the unique identity is the nonce bound to those bytes
            # and published atomically under this same lock.
            stop.arm(path, owner)
            if path.is_symlink() or not path.is_file() \
                    or path.read_text().strip() != owner:
                raise GuardExceeded("stop_owner_unauthorized")
            nonce = secrets.token_hex(16)
            stop_bytes = path.read_bytes()
            armed_at = time.time()
            record = {"schema": SCHEMA, "nonce": nonce, "owner": owner,
                      "slot": slot,
                      "stop_sha256": hashlib.sha256(stop_bytes).hexdigest(),
                      "stop_identity": _stop_identity(path),
                      "outcome": None, "reason": None, "armed_at": armed_at,
                      "expires_at": armed_at + max_seconds}
            target = _path(root, nonce)
            target.parent.mkdir(parents=True, exist_ok=True)
            _create(target, _canonical(record) + b"\n")
            pointer = _dir(root) / CURRENT
            tmp = pointer.with_suffix(".tmp." + nonce)
            _create(tmp, _canonical(record) + b"\n")
            os.replace(tmp, pointer)
            _fsync_dir(pointer.parent)
            return record
        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def terminal(root, nonce, outcome, *, reason=None, evidence=None):
    """Producer at the case boundary: complete the SAME record, immutably.

    Serialized under the existing worker lock so concurrent finishes cannot
    share a temp path or race the immutable outcome check.
    """
    if outcome not in OUTCOMES:
        raise GuardExceeded("record_invalid")
    if outcome == "failure" and not isinstance(reason, str):
        raise GuardExceeded("record_invalid")
    lock = Path(root) / LOCK_NAME
    lock.parent.mkdir(parents=True, exist_ok=True)
    with lock.open("a+") as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        try:
            return _complete_locked(root, nonce, outcome, reason=reason,
                                    evidence=evidence)
        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def _complete_locked(root, nonce, outcome, *, reason=None, evidence=None):
    """Write the immutable outcome; the caller holds the worker lock."""
    record = read(root, nonce)
    if record["outcome"] is not None:
        if (record["outcome"] == outcome
                and record.get("reason") == reason):
            return record
        raise GuardExceeded("record_conflict")
    record.update({"outcome": outcome, "reason": reason,
                   "evidence": evidence or {},
                   "terminal_at": time.time()})
    path = _path(root, nonce)
    tmp = path.with_suffix(".tmp." + nonce + "." + secrets.token_hex(4))
    _create(tmp, _canonical(record) + b"\n")
    os.replace(tmp, path)
    _fsync_dir(path.parent)
    return record


def _active(root):
    """Thousands of historical journal rows are evidence, not current state."""
    try:
        table = lease.events(root)
    except (OSError, ValueError, TypeError, GuardExceeded) as exc:
        raise GuardExceeded("journal_unreadable") from exc
    return [event for event in lease.latest(table).values()
            if event.get("state") not in lease.CLOSED]


def _prior_audit(root, nonce, stop_sha):
    try:
        journal = lease.events(root)
    except (OSError, ValueError, TypeError, GuardExceeded) as exc:
        raise GuardExceeded("journal_unreadable") from exc
    prior = None
    for event in journal:
        if event.get("event") == AUDIT_EVENT and event.get("nonce") == nonce:
            prior = event
    if prior is not None and prior.get("stop_sha256") != stop_sha:
        raise GuardExceeded("record_ambiguous")
    return prior


def _recheck_under_lock(root, nonce, owner, stop_path, now):
    """Re-read EVERY identity decision after acquiring the one worker lock.

    Returns ``(record, prior, stop_bytes, stop_sha, moved)``. ``moved`` is
    true when the STOP bytes and current pointer prove the same reservation
    but its file identity changed (the run folder was moved or copied).
    """
    record = read(root, nonce)
    if record["owner"] != owner:
        raise GuardExceeded("record_mismatch")
    if record["outcome"] is None and not expired(record, now):
        raise GuardExceeded("record_unavailable")
    holder = current(root)
    if holder is None or holder.get("nonce") != nonce \
            or holder.get("owner") != owner:
        raise GuardExceeded("record_superseded")
    if stop_path.is_symlink() or not stop_path.is_file():
        raise GuardExceeded("stop_absent")
    if stop_path.read_text().strip() != owner:
        raise GuardExceeded("stop_owner_unauthorized")
    stop_bytes = stop_path.read_bytes()
    stop_sha = hashlib.sha256(stop_bytes).hexdigest()
    if stop_sha != record["stop_sha256"]:
        raise GuardExceeded("record_mismatch")
    moved = not _same_stop_identity(record, stop_path)
    prior = _prior_audit(root, nonce, stop_sha)
    if moved and prior is not None:
        # This nonce was already retired: an identical-bytes STOP on another
        # file instance is a recreated reservation (ABA), never a move.
        raise GuardExceeded("stop_instance_mismatch")
    if prior is not None and record["outcome"] is None:
        raise GuardExceeded("record_ambiguous")
    if _active(root):
        # A live lease owns this STOP; a completed one-shot may not preempt it.
        raise GuardExceeded("lease_active")
    return record, prior, stop_bytes, stop_sha, moved


def consume(root, nonce, *, lock_path=None, now=None):
    """Consumer: retire the matching idle STOP under the existing worker lock.

    A finished reservation is retired as before. An unfinished one is retired
    only once it has expired; its record is then completed as ``failure`` /
    ``expired_without_outcome`` under the same lock, before the backup.
    """
    now = time.time() if now is None else now
    record = read(root, nonce)
    if record["outcome"] is None and not expired(record, now):
        raise GuardExceeded("record_unavailable")
    stop_path = Path(root) / STOP_NAME
    if stop_path.is_symlink() or not stop_path.is_file():
        return {"status": "absent", "owner": record["owner"], "nonce": nonce,
                "outcome": record["outcome"]}
    lock = Path(lock_path) if lock_path is not None else Path(root) / LOCK_NAME
    lock.parent.mkdir(parents=True, exist_ok=True)
    with lock.open("a+") as handle:
        try:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise GuardExceeded("reservation_lock_busy") from exc
        try:
            # The pointer, record, prior audit and STOP bytes are ALL re-read
            # under this lock, so a fresh same-owner nonce that landed while we
            # waited can never be retired by this stale consumer.
            record, prior, stop_bytes, stop_sha, moved = _recheck_under_lock(
                root, nonce, record["owner"], stop_path, now)
            if prior is not None:
                # Crash after audit, before unlink: finish it, no second audit.
                stop_path.unlink()
                return dict(prior, status="resumed")
            if record["outcome"] is None:
                # Expired without the producer's outcome: complete the SAME
                # record so the retirement below has a terminal outcome.
                record = _complete_locked(
                    root, nonce, "failure", reason=EXPIRED_REASON,
                    evidence={"expires_at": expires_at(record),
                              "observed_at": now})
            backup = _dir(root) / ("STOP." + nonce + ".bak")
            if backup.is_symlink():
                raise GuardExceeded("backup_exists")
            if backup.exists():
                # Crash after backup, before audit: reuse identical bytes.
                if backup.read_bytes() != stop_bytes:
                    raise GuardExceeded("backup_exists")
            else:
                _create(backup, stop_bytes)
            audit = {"schema": lease.SCHEMA, "event": AUDIT_EVENT,
                     "owner": record["owner"], "nonce": nonce,
                     "slot": record.get("slot"), "outcome": record["outcome"],
                     "reason": record.get("reason"), "stop_sha256": stop_sha,
                     "backup": str(backup), "at_utc": time.time()}
            if moved:
                audit["stop_identity_moved"] = True
            lease.append(root, audit)
            stop_path.unlink()
            _fsync_dir(stop_path.parent)
            return dict(audit, status="recovered")
        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


# A blocked or already-closed reservation is normal; peers keep running.
DEFERRED = frozenset((
    "record_unavailable", "record_mismatch", "record_ambiguous",
    "record_superseded", "stop_owner_unauthorized", "stop_absent",
    "stop_instance_mismatch", "lease_active", "reservation_lock_busy",
))
# Current-pointer read errors defer too: stale history must never block peers,
# and a corrupted current record should not abort unrelated runnable arms.
CURRENT_DEFERRED = DEFERRED | frozenset(("record_invalid", "record_unreadable"))


def consume_all(root, *, now=None):
    """The one shared consumer for the s6 STOP-wait path, the supervisor and
    the parallel campaign's pre-grant path.

    Only the current reservation pointer matters. STOP absence returns
    immediately; malformed or stale historical records are never scanned, so
    they cannot block peers. An unfinished current reservation is left alone
    until it expires.
    """
    now = time.time() if now is None else now
    stop_path = Path(root) / STOP_NAME
    if stop_path.is_symlink() or not stop_path.is_file():
        return []
    try:
        holder = current(root)
    except GuardExceeded as exc:
        if exc.reason not in CURRENT_DEFERRED:
            raise
        return [{"slot": None, "status": "deferred", "reason": exc.reason}]
    if holder is None:
        return []
    nonce = holder.get("nonce")
    try:
        record = read(root, nonce)
    except GuardExceeded as exc:
        if exc.reason not in CURRENT_DEFERRED:
            raise
        return [{"slot": None, "status": "deferred", "reason": exc.reason}]
    if record["outcome"] is None and not expired(record, now):
        return []
    try:
        audit = consume(root, record["nonce"], now=now)
    except GuardExceeded as exc:
        if exc.reason not in CURRENT_DEFERRED:
            raise
        return [{"slot": record.get("slot"), "status": "deferred",
                 "reason": exc.reason}]
    return [{"slot": record.get("slot"),
             "status": "absent" if audit.get("status") == "absent"
             else "recovered",
             "outcome": audit.get("outcome", record["outcome"]),
             "reason": audit.get("reason", record.get("reason")),
             "event": audit.get("event", audit.get("status"))}]


def main(argv=None):
    """Outer-watcher producer + s6/supervisor consumer CLI."""
    parser = argparse.ArgumentParser(description="terminal STOP lifecycle")
    parser.add_argument("action", choices=("arm", "finish", "consume"))
    parser.add_argument("--root", required=True)
    parser.add_argument("--owner")
    parser.add_argument("--slot")
    parser.add_argument("--nonce")
    parser.add_argument("--outcome", choices=OUTCOMES)
    parser.add_argument("--reason")
    parser.add_argument("--max-seconds", type=float,
                        default=DEFAULT_MAX_SECONDS,
                        help="reservation lifetime for arm (%d..%d, default %d)"
                        % (MIN_MAX_SECONDS, MAX_MAX_SECONDS,
                           DEFAULT_MAX_SECONDS))
    args = parser.parse_args(argv)
    if args.action == "arm":
        if not args.owner:
            parser.error("arm requires --owner")
        try:
            _check_max_seconds(args.max_seconds)
        except GuardExceeded:
            parser.error("--max-seconds must be between %d and %d"
                         % (MIN_MAX_SECONDS, MAX_MAX_SECONDS))
        print(json.dumps(arm(args.root, args.owner, slot=args.slot,
                             max_seconds=args.max_seconds),
                         sort_keys=True))
    elif args.action == "finish":
        if not args.nonce or not args.outcome:
            parser.error("finish requires --nonce and --outcome")
        print(json.dumps(terminal(args.root, args.nonce, args.outcome,
                                  reason=args.reason), sort_keys=True))
    else:
        print(json.dumps(consume_all(args.root), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
