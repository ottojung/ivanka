"""Durable controller liveness and watchdog availability records.

A heartbeat states which lease is being supervised and which live kernel task
writes it. It is not a benchmark result and is never used to claim completion.
The watchdog availability record is what lets admission prove that an
independent observer is running before a new arm may own a container.
"""
import hashlib
import json
import math
import os
import stat
import tempfile
import time
from pathlib import Path

from . import proc, store
from .errors import GuardExceeded

SCHEMA = "ivanka.watchdog-heartbeat.v1"
ALIVE_SCHEMA = "ivanka.watchdog-alive.v1"
WITHDRAWN_SCHEMA = "ivanka.watchdog-withdrawn.v1"
ALIVE_MAX_AGE = 30.0
# Readiness records are tiny. A bounded read keeps a foreign or damaged file
# from turning admission into an unbounded allocation.
RECORD_LIMIT = 1 << 20
# Replacement is rare; a bounded retry fails closed instead of spinning when
# the path never stabilizes.
REPLACE_RETRIES = 8


def path(root, worker):
    """Stable per-lease path; worker ids never become path fragments."""
    digest = hashlib.sha256(str(worker).encode()).hexdigest()[:16]
    return Path(root) / (".watchdog-heartbeat-%s.json" % digest)


def alive_path(root):
    return Path(root) / ".watchdog-alive.json"


def identity(pid, table=None):
    """Identify the emitting task with immutable kernel facts only."""
    table = proc.snapshot() if table is None else table
    record = table.get(int(pid))
    if record is None or any(record.get(key) is None for key in
                             ("starttime", "pid_ns", "cmdline_sha")):
        raise GuardExceeded("binding_unavailable")
    return {"pid": int(pid),
            "fingerprint": [record["starttime"], record["pid_ns"]],
            "cmdline_sha": record["cmdline_sha"]}


def _write(target, event):
    target = Path(target)
    fd, temporary = tempfile.mkstemp(prefix=".heartbeat-", dir=str(target.parent))
    try:
        with os.fdopen(fd, "w") as handle:
            handle.write(json.dumps(event, sort_keys=True) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, target)
    except BaseException:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def read_record(path, *, limit=RECORD_LIMIT):
    """Read one complete record from the inode currently at ``path``.

    ``_write`` publishes a new inode with ``os.replace``: a failed observation
    can withdraw a still-readable ALIVE record. A reader that opened the old
    inode before that replacement must not report its stale bytes afterwards,
    or admission is granted after the watchdog declared itself unable to
    observe. Bracket the read with the path identity and retry on the current
    inode; exhaustion fails closed.
    """
    path = Path(path)
    for attempt in range(REPLACE_RETRIES + 1):
        try:
            before = path.lstat()
            if not stat.S_ISREG(before.st_mode) or before.st_size > limit:
                raise GuardExceeded("watchdog_unavailable")
            raw = path.read_bytes()
            after = path.lstat()
        except OSError as exc:
            raise GuardExceeded("watchdog_unavailable") from exc
        if ((before.st_dev, before.st_ino) == (after.st_dev, after.st_ino)
                and stat.S_ISREG(after.st_mode)):
            if len(raw) > limit:
                raise GuardExceeded("watchdog_unavailable")
            return raw
        if attempt == REPLACE_RETRIES:
            raise GuardExceeded("watchdog_unavailable")
    raise GuardExceeded("watchdog_unavailable")


def read_parsed(path):
    """Parse one strict UTF-8 JSON object from the inode currently at ``path``.

    Returns ``(row, raw)`` where ``raw`` is exactly the bounded byte record
    that was parsed, so a caller digesting the record digests the bytes it
    decided on. ``read_record`` already refuses symlinks, special files,
    oversized records and replaced inodes; decoding explicitly keeps
    ``json.loads(bytes)`` from sniffing UTF-16/32 or UTF-8-sig BOMs that the
    journal readers refuse as damage. Every damaged shape is one
    ``heartbeat_unreadable`` refusal.
    """
    try:
        raw = read_record(path)
        row = json.loads(raw.decode("utf-8"))
    except GuardExceeded as exc:
        raise GuardExceeded("heartbeat_unreadable") from exc
    except (ValueError, RecursionError) as exc:
        raise GuardExceeded("heartbeat_unreadable") from exc
    if not isinstance(row, dict):
        raise GuardExceeded("heartbeat_unreadable")
    return row, raw


def emit(root, worker, *, pid=None, table=None, cid=None, monotonic=None,
         wall=None, target=None):
    """Write one controller heartbeat atomically with fresh liveness times."""
    found = identity(os.getpid() if pid is None else pid, table)
    event = {"schema": SCHEMA, "lease": str(worker), "pid": found["pid"],
             "fingerprint": found["fingerprint"],
             "cmdline_sha": found["cmdline_sha"], "cid": cid,
             "at_monotonic": (monotonic or time.monotonic)(),
             "at_utc": (wall or time.time)()}
    _write(target or path(root, worker), event)
    return event


class Emitter:
    """Controller-side writer refreshed throughout one bounded arm."""

    def __init__(self, root, worker, *, pid=None, target=None):
        self.root = root
        self.worker = worker
        self.pid = pid
        self.target = target or path(root, worker)
        self.cid = None

    def before_spawn(self):
        """Establish controller identity before any container exists."""
        self.cid = None
        return self.refresh()

    def bound(self, cid):
        """Attach the exact CID once the controller has issued it."""
        self.cid = cid
        return self.refresh()

    def refresh(self):
        return emit(self.root, self.worker, pid=self.pid, cid=self.cid,
                    target=self.target)


NAMESPACE_TTL_SECONDS = 20.0


def _namespace_verified(cache, graphroot, now, ttl=NAMESPACE_TTL_SECONDS):
    if not isinstance(cache, dict):
        return False
    at = cache.get("verified_at")
    return (cache.get("graphroot") == str(graphroot)
            and isinstance(at, (int, float)) and math.isfinite(at)
            and 0 <= now - at <= ttl)


def ping(root, *, storage_conf=None, graphroot=None, env=None, pid=None,
         table=None, wall=None, target=None, namespace_cache=None,
         namespace_ttl=NAMESPACE_TTL_SECONDS):
    """Advertise readiness only after store and own-identity checks pass.

    A watchdog that cannot see its pinned store or its own kernel identity is
    not observing anything and must not unblock admissions. Namespace
    verification may be cached for a bounded TTL to keep heartbeat refreshes
    below the readiness max-age.
    """
    clock = wall or time.time
    now = clock()
    if storage_conf is not None or graphroot is not None:
        if not _namespace_verified(namespace_cache, graphroot, now,
                                   ttl=namespace_ttl):
            pinned = store.pin_env(env, storage_conf=storage_conf)
            store.verify_namespace(pinned, graphroot)
            if isinstance(namespace_cache, dict):
                namespace_cache.clear()
                namespace_cache.update({"graphroot": str(graphroot),
                                        "verified_at": now})
    found = identity(os.getpid() if pid is None else pid, table)
    event = {"schema": ALIVE_SCHEMA, "at_utc": now,
             "pid": found["pid"], "fingerprint": found["fingerprint"],
             "cmdline_sha": found["cmdline_sha"], "graphroot": str(graphroot)}
    _write(target or alive_path(root), event)
    return event


def advertise(root, *, storage_conf, graphroot, env=None, **kwargs):
    """Watchdog-only entry point: no readiness without a verified store."""
    if storage_conf is None or graphroot is None:
        raise GuardExceeded("watchdog_unready")
    return ping(root, storage_conf=storage_conf, graphroot=graphroot,
                env=env, **kwargs)


def withdraw(root, *, target=None, wall=None, reason=None):
    """Replace the ALIVE record with an explicit failed-state marker.

    An observation that failed closed leaves the watchdog unable to certify a
    future admission until a clean observation advertises again. The marker is
    written atomically, carries the reason, and is never mistaken for a live
    readiness record by any consumer of the ALIVE schema.
    """
    event = {"schema": WITHDRAWN_SCHEMA,
             "at_utc": (wall or time.time)(),
             "reason": str(reason or "watchdog_failed")}
    _write(target or alive_path(root), event)
    return event


def read_alive(root, *, wall=None, max_age=ALIVE_MAX_AGE, target=None,
               snapshot=None):
    """Refuse readiness that is absent, stale, future-dated or PID-reused."""
    clock = wall if wall is not None else time.time
    source = Path(target or alive_path(root))
    try:
        event = json.loads(read_record(source).decode("utf-8").splitlines()[-1])
        at = float(event["at_utc"]) if isinstance(event, dict) else None
    except (OSError, ValueError, IndexError, TypeError, KeyError) as exc:
        raise GuardExceeded("watchdog_unavailable") from exc
    if not isinstance(event, dict) or event.get("schema") != ALIVE_SCHEMA:
        raise GuardExceeded("watchdog_unavailable")
    if at is None or not math.isfinite(at):
        raise GuardExceeded("watchdog_unavailable")
    age = clock() - at
    if age < 0 or not math.isfinite(age) or age > max_age:
        raise GuardExceeded("watchdog_unavailable")
    if snapshot is not None:
        pid = event.get("pid")
        finger = event.get("fingerprint")
        record = snapshot().get(pid) if isinstance(pid, int) else None
        expected = tuple(finger) if isinstance(finger, list) and len(finger) == 2 else None
        if (record is None or expected is None or expected[0] is None
                or expected[1] is None
                or (record.get("starttime"), record.get("pid_ns")) != expected):
            raise GuardExceeded("watchdog_unavailable")
    return event
