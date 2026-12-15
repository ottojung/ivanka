"""Prospective immutable journal frontier for a newly acquired lease.

A damaged historical line must not be deleted or silently parsed as success.
A fresh lease can instead bind an exact pre-acquisition byte frontier. This
module validates that prefix and every post-frontier observation. It never
modifies the journal, issues readiness or authorizes a worker. Existing
unbound or reused leases retain strict historical readback.
"""
from contextlib import contextmanager
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat
import time

from .errors import GuardExceeded

SCHEMA_V1 = "ivanka.watchdog-acquisition-frontier.v1"
# v2 adds the logical (quarantine-normalized) digest. The raw digest stays
# authoritative; the logical one only validates a journal the offline
# quarantine tool has already replaced with that exact logical form.
SCHEMA_V2 = "ivanka.watchdog-acquisition-frontier.v2"
SCHEMA = SCHEMA_V2
SUPPORTED_SCHEMAS = (SCHEMA_V1, SCHEMA_V2)
EVENT_SCHEMA = "ivanka.watchdog-evidence.v1"
EVIDENCE_NAME = ".watchdog-evidence.jsonl"
CID = re.compile(r"[0-9a-f]{64}\Z")
# Quarantine replacements are rare offline maintenance. A bounded retry fails
# closed instead of spinning if the path never stabilizes.
REPLACE_RETRIES = 8


def require(ok):
    if not ok:
        raise GuardExceeded("journal_unreadable")


def _path_identity(path):
    try:
        info = os.stat(path, follow_symlinks=False)
    except FileNotFoundError:
        return None
    return info.st_dev, info.st_ino


@contextmanager
def _snapshot(root):
    """Yield the journal bytes while holding the shared flock of their inode.

    The lock stays held for the whole body. Quarantine takes the exclusive
    flock of the same inode before replacing the path, so a caller that binds
    the yielded bytes into another durable record is serialized against that
    replacement.

    Quarantine publishes a new inode with ``os.replace`` while holding the old
    inode's exclusive flock. A reader that opened the old inode before waiting
    can acquire the shared lock after that replacement; reading it would bind
    an acquisition frontier that no later readback of the path can validate.
    Revalidate under the lock and retry on the current inode.
    """
    path = Path(root) / EVIDENCE_NAME
    if not path.exists() and not path.is_symlink():
        yield b""
        return
    for attempt in range(REPLACE_RETRIES + 1):
        try:
            # O_NONBLOCK keeps a foreign FIFO from blocking the open; the
            # regular-file check below then refuses it like any other shape.
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        except FileNotFoundError as exc:
            # The path was present before the lock but vanished; never report
            # a lost journal as an empty one.
            raise GuardExceeded("journal_unavailable") from exc
        except OSError as exc:
            raise GuardExceeded("journal_unavailable") from exc
        with os.fdopen(fd, "rb") as stream:
            try:
                fcntl.flock(stream, fcntl.LOCK_SH)
                info = os.fstat(stream.fileno())
                require(stat.S_ISREG(info.st_mode))
                superseded = (info.st_dev, info.st_ino) != _path_identity(path)
                raw = None if superseded else stream.read()
            except OSError as exc:
                raise GuardExceeded("journal_unavailable") from exc
            if superseded:
                if attempt == REPLACE_RETRIES:
                    raise GuardExceeded("journal_replaced")
                continue
            yield raw
            return


def raw_journal(root):
    """Read the journal inode currently at the path, never a superseded one."""
    with _snapshot(root) as raw:
        return raw


@contextmanager
def held(root):
    """Yield the acquisition frontier while quarantine stays locked out.

    ``cursor`` releases its shared flock before the caller can append the
    lease that binds the frontier. Quarantine takes the exclusive flock of the
    same inode and then replaces the path, so it could run in that window and
    leave a durable lease bound to bytes that are no longer there. Keeping the
    shared lock across the binding append serializes the two: quarantine sees
    either the pre-acquisition journal or an already durable lease.
    """
    with _snapshot(root) as raw:
        yield _cursor(root, raw)


def cursor(root):
    with _snapshot(root) as raw:
        return _cursor(root, raw)


def _cursor(root, raw):
    # Do not place an acquisition frontier inside a torn unfinished line.
    require(not raw or raw.endswith(b"\n"))
    # Unknown corruption is an admission failure, not a reason to waste a
    # benchmark attempt and discover the same failure at finalization.
    # A snapshot may be extended after this read; any later damage remains
    # strictly rejected by read_bound.
    from . import lease, watchdog
    events = None
    now = time.time()
    for line in raw.splitlines():
        if not line.strip():
            continue
        try:
            complete(line)
        except GuardExceeded:
            if events is None:
                events = lease.events(root)
            for row in recover(root, line, events, watchdog._recover_torn_teardown):
                if row.get("recovered_from_partial_write"):
                    require(_time(row.get("at_utc")) and row["at_utc"] < now)
    from . import evidence_quarantine
    logical = evidence_quarantine.normalized(raw)
    return {"schema": SCHEMA, "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(),
            "normalized_bytes": len(logical),
            "normalized_sha256": hashlib.sha256(logical).hexdigest()}


def complete(line):
    # Decode explicitly: json.loads(bytes) auto-detects UTF-16/32 and UTF-8-sig
    # BOMs, so it could accept a record that the evidence reader refuses as
    # journal damage. The journal is UTF-8 by contract.
    try:
        row = json.loads(line.decode("utf-8"))
    except (ValueError, UnicodeError) as exc:
        raise GuardExceeded("journal_unreadable") from exc
    require(isinstance(row, dict) and row.get("schema") == EVENT_SCHEMA)
    return row


def canonical(row):
    return json.dumps(row, sort_keys=True, default=str).encode()


def _time(value):
    return type(value) in (float, int) and math.isfinite(value)


def historical_failure(line, events):
    """Recognize only the two exact durable failure-prefix shapes.

    The returned marker is explicitly a failed, partial observation. An
    absent worker identity stays unknown. The complete appended event is
    retained independently; raw bytes remain authoritative.
    """
    # Canonical record was truncated after result, at the beginning of the
    # next key; a later full canonical record was appended to the same line.
    marker = b', "result": "fail_closed", "'
    cut = line.find(marker)
    require(cut >= 0)
    end = cut + len(marker)
    tail = line[end:]
    split = tail.find(b'{"action": ')
    require(split in (0, 1))
    key_prefix = tail[:split]
    require(key_prefix in (b"", b"r"))
    prefix = line[:end-3] + b"}"
    try:
        partial = json.loads(prefix)
    except (ValueError, UnicodeError) as exc:
        raise GuardExceeded("journal_unreadable") from exc
    require(set(partial) == {"action", "at_utc", "cid", "cid_source", "durable_start",
                             "enforcement", "kernel_enforcement", "lease_state",
                             "observations", "process_group", "reason", "result"}
            and canonical(partial) == prefix and _time(partial.get("at_utc"))
            and partial.get("result") == "fail_closed"
            and partial.get("reason") == "inspection_unavailable"
            and partial.get("enforcement") == "userspace_observed"
            and partial.get("kernel_enforcement") is False
            and partial.get("process_group") is None)
    following = complete(tail[split:])
    require(canonical(following) == tail[split:]
            and _time(following.get("at_utc"))
            and following["at_utc"] >= partial["at_utc"])
    cid = partial.get("cid")
    worker = None
    if (partial.get("action") == "teardown" and partial.get("lease_state") == "bound"
            and isinstance(cid, str) and CID.fullmatch(cid)
            and partial.get("cid_source") == "journal"
            and isinstance(partial.get("observations"), dict)
            and _time(partial.get("durable_start"))
            and key_prefix == b"r"):
        from . import lease
        owners = {e.get("lease") for e in events if e.get("cid") == cid}
        require(len(owners) == 1 and None not in owners)
        worker = owners.pop()
        scoped = [e for e in events if e.get("lease") == worker]
        close = lease.latest(scoped).get(worker, {})
        require(close.get("state") == "reconciled" and close.get("reason") == "proven_absent"
                and close.get("cid") == cid and _time(close.get("at_utc"))
                and any(e.get("mode") == "pilot" and e.get("state") == "active"
                        and e.get("cid") == cid and _time(e.get("at_utc"))
                        and e["at_utc"] == partial["durable_start"]
                        and e["at_utc"] <= partial["at_utc"] <= close["at_utc"] for e in scoped))
    else:
        require(partial.get("action") == "none" and partial.get("lease_state") == "absent"
                and cid is None and partial.get("cid_source") is None
                and partial.get("durable_start") is None and partial.get("observations") == {}
                and key_prefix == b"")
    return ({"schema": EVENT_SCHEMA, "worker": worker, "result": "fail_closed",
             "reason": "interrupted_evidence_write", "action": partial["action"],
             "at_utc": partial["at_utc"], "cid": cid,
             "raw_line_sha256": hashlib.sha256(line).hexdigest(),
             "recovered_from_partial_write": True,
             "unattributed": worker is None}, following)


def historical_inspection_interruption(line, events):
    """Recognize the exact first-inspection heartbeat truncation boundary.

    A historical pilot observation was interrupted before its reason or
    outcome was written. Preserve it as an explicit failed observation;
    never invent the missing fields or admit an active or ambiguous owner.
    """
    cut = line.find(b'{"action": ', 1)
    require(cut > 0)
    prefix, tail = line[:cut], line[cut:]
    marker = b', "heartbeat": {"ag'
    require(prefix.endswith(marker))
    # Complete only the known JSON framing, not the missing observation.
    raw = prefix[:-len(marker)] + b"}}"
    try:
        partial = json.loads(raw)
    except (ValueError, UnicodeError) as exc:
        raise GuardExceeded("journal_unreadable") from exc
    require(isinstance(partial, dict) and canonical(partial) == raw
            and set(partial) == {"action", "at_utc", "cid", "cid_source",
                                "durable_start", "enforcement", "kernel_enforcement",
                                "lease_state", "observations"}
            and partial["action"] == "teardown"
            and partial["cid_source"] == "journal"
            and partial["lease_state"] == "bound"
            and partial["enforcement"] == "userspace_observed"
            and partial["kernel_enforcement"] is False
            and partial["observations"] == {"binding_sample": {
                "sample_after_inspect": False, "stage": "first_exact_cid_inspect"}}
            and partial["observations"]["binding_sample"]["sample_after_inspect"] is False)
    cid, at, start = (partial[k] for k in ("cid", "at_utc", "durable_start"))
    require(isinstance(cid, str) and CID.fullmatch(cid)
            and _time(at) and _time(start) and start <= at)
    following = complete(tail)
    require(canonical(following) == tail and _time(following.get("at_utc"))
            and following["at_utc"] >= at)
    from . import lease
    owners = {e.get("lease") for e in events if e.get("cid") == cid}
    require(len(owners) == 1 and None not in owners)
    worker = owners.pop()
    scoped = [e for e in events if e.get("lease") == worker]
    close = lease.latest(scoped).get(worker, {})
    require(close.get("state") == "reconciled" and close.get("reason") == "proven_absent"
            and close.get("cid") == cid and _time(close.get("at_utc"))
            and at <= close["at_utc"]
            and all(e.get("owner", e.get("lease")) == worker for e in scoped)
            and any(e.get("state") == "active" and e.get("mode") == "pilot"
                    and e.get("cid") == cid and e.get("at_utc") == start
                    for e in scoped))
    return ({"schema": EVENT_SCHEMA, "worker": worker, "cid": cid,
             "at_utc": at, "action": "teardown", "result": "fail_closed",
             "reason": "interrupted_evidence_write",
             "raw_line_sha256": hashlib.sha256(line).hexdigest(),
             "partial_record_sha256": hashlib.sha256(prefix).hexdigest(),
             "recovered_from_partial_write": True}, following)


def recover(root, line, events, legacy_recover):
    """Read a torn prefix, never accept an arbitrary malformed record."""
    try:
        return legacy_recover(root, line.decode("utf-8"))
    except (GuardExceeded, UnicodeError):
        pass
    try:
        return historical_failure(line, events)
    except GuardExceeded:
        pass
    try:
        return historical_inspection_interruption(line, events)
    except GuardExceeded:
        pass
    from . import evidence_quarantine
    return evidence_quarantine.recover_interleaved(root, line, events)


def _require_bound(bound):
    """Reject a malformed acquisition frontier before any byte comparison."""
    require(isinstance(bound, dict) and bound.get("schema") in SUPPORTED_SCHEMAS
            and type(bound.get("bytes")) is int
            and bound["bytes"] >= 0 and isinstance(bound.get("sha256"), str)
            and CID.fullmatch(bound["sha256"]))
    if bound["schema"] == SCHEMA_V2:
        require(type(bound.get("normalized_bytes")) is int
                and bound["normalized_bytes"] >= 0
                and isinstance(bound.get("normalized_sha256"), str)
                and CID.fullmatch(bound["normalized_sha256"]))


def _bound_offset(raw, bound):
    """Return the validated raw offset of a bound acquisition frontier.

    The exact raw prefix is the primary proof. The offline quarantine tool
    replaces the journal with its normalized form while preserving every
    complete record; when the journal at the path is exactly that logical
    form, the recorded logical prefix must match instead. Any other
    difference stays unreadable.
    """
    offset = bound["bytes"]
    if (offset <= len(raw) and (offset == 0 or raw[offset-1:offset] == b"\n")
            and hashlib.sha256(raw[:offset]).hexdigest() == bound["sha256"]):
        return offset
    if bound["schema"] == SCHEMA_V1:
        raise GuardExceeded("journal_unreadable")
    from . import evidence_quarantine
    require(raw == evidence_quarantine.normalized(raw))
    offset = bound["normalized_bytes"]
    require(offset <= len(raw) and (offset == 0 or raw[offset-1:offset] == b"\n")
            and hashlib.sha256(raw[:offset]).hexdigest()
            == bound["normalized_sha256"])
    return offset


@contextmanager
def held_bound(root, bound):
    """Prove a bound frontier and keep the journal locked until released.

    A caller that turns the proof into durable authority (the spawn permit)
    must not allow a replacement between them: a repair that replaces the
    journal after the proof would leave authority for an arm whose evidence
    can never be read back. Hold the shared flock every replacing writer
    needs - quarantine takes its exclusive form - until the publication is
    durable. Applies exactly the read_bound prefix rule to the snapshot.
    """
    _require_bound(bound)
    with _snapshot(root) as raw:
        _bound_offset(raw, bound)
        # read_bound refuses a torn final line after the frontier. Binding
        # durable authority here would strand the lease, so apply the same
        # rule: a concurrent appender holds the exclusive flock, so under this
        # snapshot an unfinished tail can only come from a crashed writer.
        require(not raw or raw.endswith(b"\n"))
        yield


def read_bound(root, ident, *, events, strict_reader, legacy_recover):
    """Return all exact events, accepting old damage only before a bound cursor."""
    scoped = [e for e in events if e.get("lease") == str(ident)]
    initial = [e for e in scoped if e.get("state") == "active"
               and e.get("pid") is None and e.get("helper") is not True]
    if len(initial) != 1 or not initial[0].get("watchdog_acquisition_frontier"):
        return strict_reader(root)
    first = initial[0]
    bound = first["watchdog_acquisition_frontier"]
    _require_bound(bound)
    require(scoped[0] == first and _time(first.get("at_utc"))
            and all(e.get("owner", e.get("lease")) == first.get("owner", first.get("lease"))
                    for e in scoped)
            and all(e.get("at_utc") == first["at_utc"] for e in scoped
                    if e.get("state") == "active"))
    cids = {e.get("cid") for e in scoped if isinstance(e.get("cid"), str)}
    raw = raw_journal(root)
    offset = _bound_offset(raw, bound)
    require(not raw or raw.endswith(b"\n"))
    rows = []
    for line in raw[:offset].splitlines():
        if not line.strip():
            continue
        try:
            parts = [complete(line)]
        except GuardExceeded:
            parts = recover(root, line, events, legacy_recover)
        for event in parts:
            if event.get("recovered_from_partial_write"):
                # Old anonymous failure remains explicit. A fresh lease
                # cannot use it as success, and its timestamp cannot overlap.
                require(_time(event.get("at_utc")) and event["at_utc"] < first["at_utc"])
                require(event.get("worker") != str(ident) and event.get("cid") not in cids)
            if event.get("worker") == str(ident) or event.get("cid") in cids:
                # No fresh-acquisition shortcut for an identity that already
                # had a watchdog observation or blocked admission.
                raise GuardExceeded("journal_unreadable")
            rows.append(event)
    for line in raw[offset:].splitlines():
        if line.strip():
            # Any later damage, even apparently recoverable, fails closed.
            rows.append(complete(line))
    return rows
