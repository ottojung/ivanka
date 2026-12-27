"""Real /proc snapshot. Unavailable RSS stays None, never zero.

Each field is read independently. In particular, an unreadable ``status``
(VmRSS) must NOT discard an otherwise readable ``stat`` / ``ns/pid`` record:
the child keeps its structural identity (ppid, starttime, pid_ns) so
``tree.members`` still counts it and ``tree.rss_bytes`` fails closed with
``measurement_unavailable`` instead of silently dropping a large-RSS member.

Only a missing VmRSS triggers additional stat reads. An otherwise readable
live task may be sampled up to three more times within the same snapshot, with its exact
starttime and PID namespace rechecked before accepting the measurement.
A null VmRSS may be skipped only when the exact task is proven exited.
A live unreadable VmRSS is never converted to zero.

A process that exits between the directory listing and its first ``stat``
read leaves no /proc entry behind. Its PID names no process any more, so it
is left out of the table rather than kept as a record of unknown identity:
such a record could be a member of any process group and so made every
group-absence proof fail on a busy host (about one snapshot in twenty on
marceline-dev with the campaign paused), which left a finished COPY build's
lease unreleased. A /proc entry that is still there after an unreadable
``stat`` stays a structurally unavailable record and still fails closed.
"""
import hashlib
import os
import time
from pathlib import Path

EXIT_STATES = frozenset(("Z", "X", "x"))


def _stat(entry):
    """Return (state, ppid, pgid, starttime) from one /proc/<pid>/stat read."""
    raw = (entry / "stat").read_text()
    if int(raw.split(" ", 1)[0]) != int(entry.name):
        raise ValueError("stat PID differs from proc entry")
    after = raw.rsplit(")", 1)[1].split()
    return after[0], int(after[1]), int(after[2]), int(after[19])


def _rss(entry):
    """Read the same VmRSS field used by the ordinary snapshot."""
    for line in (entry / "status").read_text().splitlines():
        if line.startswith("VmRSS:"):
            parts = line.split()
            return int(parts[1]) * 1024 if len(parts) >= 2 and parts[1].isdigit() else None
    return None


RSS_REREAD_LIMIT = 3
RSS_REREAD_PAUSE_SECONDS = 0.001


def _reread_missing_rss(entry, record, first):
    """Bounded same-task observations; never omit or retry the whole roster.

    Only successfully read status files without VmRSS qualify. Each attempt
    must reprove the immutable identity before accepting RSS or exit. Any
    read error or identity change terminates the retry, still fail-closed.
    """
    for attempt in range(RSS_REREAD_LIMIT):
        if attempt:
            time.sleep(RSS_REREAD_PAUSE_SECONDS)
        try:
            rss = _rss(entry)
        except OSError as exc:
            record["status_error"] = type(exc).__name__
            return
        try:
            final = _stat(entry)
            namespace = os.stat(entry / "ns" / "pid").st_ino
        except (OSError, ValueError, IndexError) as exc:
            record["stat_second_error"] = type(exc).__name__
            return
        if final[3] != first[3] or namespace != record["pid_ns"]:
            record["stat_second_error"] = "identity_changed"
            record["structural_unavailable"] = True
            return
        record["state"] = final[0]
        record["rss"] = rss
        record["exit_proven"] = rss is None and final[0] in EXIT_STATES
        if rss is not None or record["exit_proven"]:
            return


def _vanished(entry):
    """True only when the /proc entry itself is gone: the process has exited
    and been reaped, so no process holds this PID now."""
    try:
        os.lstat(entry)
    except FileNotFoundError:
        return True
    except OSError:
        return False
    return False


def _record(entry):
    """Read one /proc entry, preserving every fact that could be read.

    ``structural_unavailable`` is True only when the immutable identity facts
    themselves could not be read; a null ``rss`` with intact identity is a
    measurement gap, not an identity gap, and is handled by ``tree.rss_bytes``.
    ``exit_proven`` requires matching starttime and a final Z/X/x state.
    Readable RSS records pay no extra stat read; a missing field may trigger
    bounded, identity-checked rereads.
    """
    pid = int(entry.name)
    record = {"pid": pid, "ppid": None, "pgid": None,
              "starttime": None, "pid_ns": None, "cmdline_sha": None,
              "state": None, "exit_proven": False, "rss": None,
              "stat_first_error": None, "stat_second_error": None,
              "status_error": None, "cgroup": None,
              "structural_unavailable": False}
    first = None
    try:
        first = _stat(entry)
        state, ppid, pgid, start = first
        record["state"] = state
        record["ppid"] = ppid
        record["pgid"] = pgid  # stat field 5, exact process group
        record["starttime"] = start  # stat field 22
    except (FileNotFoundError, ProcessLookupError) as exc:
        if _vanished(entry):
            return None
        record["stat_first_error"] = type(exc).__name__
    except (OSError, ValueError, IndexError) as exc:
        record["stat_first_error"] = type(exc).__name__
    try:
        record["pid_ns"] = os.stat(entry / "ns" / "pid").st_ino
    except OSError as exc:
        record["pid_ns_error"] = type(exc).__name__
    try:
        record["cmdline_sha"] = hashlib.sha256(
            (entry / "cmdline").read_bytes()).hexdigest()
    except OSError as exc:
        record["cmdline_error"] = type(exc).__name__
    try:
        record["rss"] = _rss(entry)
    except OSError as exc:
        record["status_error"] = type(exc).__name__
    try:
        record["cgroup"] = (entry / "cgroup").read_text().strip()
    except OSError:
        pass
    # Frequent snapshots (especially pilot runs) must not pay a second stat
    # read for every process. Only a null VmRSS needs an exit proof; a readable
    # RSS already provides the real measurement.
    if first is not None and record["rss"] is None:
        try:
            second = _stat(entry)
            if second[3] != first[3]:
                record["stat_second_error"] = "identity_changed"
                record["structural_unavailable"] = True
            else:
                record["state"] = second[0]
                record["exit_proven"] = (
                    second[0] in EXIT_STATES and record["pid_ns"] is not None
                    and record["status_error"] is None)
                if (second[0] not in EXIT_STATES and record["pid_ns"] is not None
                        and record["status_error"] is None):
                    _reread_missing_rss(entry, record, first)
        except (OSError, ValueError, IndexError) as exc:
            # Diagnostic only. No error class is an exit proof; a later probe
            # may not skip a live or ambiguous RSS observation.
            record["stat_second_error"] = type(exc).__name__
    if any(record[key] is None for key in ("ppid", "starttime", "pid_ns")):
        record["structural_unavailable"] = True
    return record


def _unavailable(pid):
    return {"pid": pid, "ppid": None, "pgid": None,
            "starttime": None, "pid_ns": None,
            "cmdline_sha": None, "state": None,
            "exit_proven": False, "rss": None,
            "stat_first_error": None, "stat_second_error": None,
            "status_error": None, "cgroup": None,
            "structural_unavailable": True}


def snapshot(root="/proc"):
    """Return {pid: record}; unreadable RSS is null, structural facts survive.

    A PID whose /proc entry disappears while it is read is left out: it has
    exited and been reaped."""
    table = {}
    for entry in Path(root).iterdir():
        if not entry.name.isdecimal():
            continue
        pid = int(entry.name)
        try:
            record = _record(entry)
        except (OSError, ValueError, IndexError):
            record = None if _vanished(entry) else _unavailable(pid)
        if record is not None:
            table[pid] = record
    return table
