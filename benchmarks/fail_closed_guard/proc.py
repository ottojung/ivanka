"""Real /proc snapshot. Unavailable RSS stays None, never zero.

Each field is read independently. In particular, an unreadable ``status``
(VmRSS) must NOT discard an otherwise readable ``stat`` / ``ns/pid`` record:
the child keeps its structural identity (ppid, starttime, pid_ns) so
``tree.members`` still counts it and ``tree.rss_bytes`` fails closed with
``measurement_unavailable`` instead of silently dropping a large-RSS member.

Only a missing VmRSS triggers additional stat reads. An otherwise readable
live task may receive at most two additional reads in the same snapshot, with its exact
starttime and PID namespace rechecked before accepting the measurement.
A null VmRSS may be skipped only when the exact task is proven exited.
A live unreadable VmRSS is never converted to zero.
"""
import hashlib
import os
import time
from pathlib import Path

EXIT_STATES = frozenset(("Z", "X", "x"))
RSS_FINAL_REREAD_DELAY_SECONDS = 0.001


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


def _reread_missing_rss(entry, record, first):
    """One same-task observation; return true only for another clean live gap.

    Called only after successful status and matching live stat reads. The
    final identity check precedes acceptance of any new RSS or exit proof.
    """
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
    return rss is None and final[0] not in EXIT_STATES


def _record(entry):
    """Read one /proc entry, preserving every fact that could be read.

    ``structural_unavailable`` is True only when the immutable identity facts
    themselves could not be read; a null ``rss`` with intact identity is a
    measurement gap, not an identity gap, and is handled by ``tree.rss_bytes``.
    ``exit_proven`` requires matching starttime and a final Z/X/x state.
    Readable RSS records pay no extra stat read; a missing field may trigger
    at most two bounded, identity-checked rereads.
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
                    if _reread_missing_rss(entry, record, first):
                        # A single short yield covers a narrow live-to-exit gap.
                        # A third missing value or any error remains fatal.
                        time.sleep(RSS_FINAL_REREAD_DELAY_SECONDS)
                        _reread_missing_rss(entry, record, first)
        except (OSError, ValueError, IndexError) as exc:
            # Diagnostic only. No error class is an exit proof; a later probe
            # may not skip a live or ambiguous RSS observation.
            record["stat_second_error"] = type(exc).__name__
    if any(record[key] is None for key in ("ppid", "starttime", "pid_ns")):
        record["structural_unavailable"] = True
    return record


def snapshot(root="/proc"):
    """Return {pid: record}; unreadable RSS is null, structural facts survive."""
    table = {}
    for entry in Path(root).iterdir():
        if not entry.name.isdecimal():
            continue
        pid = int(entry.name)
        try:
            table[pid] = _record(entry)
        except (OSError, ValueError, IndexError):
            table[pid] = {"pid": pid, "ppid": None, "pgid": None,
                          "starttime": None, "pid_ns": None,
                          "cmdline_sha": None, "state": None,
                          "exit_proven": False, "rss": None,
                          "stat_first_error": None, "stat_second_error": None,
                          "status_error": None, "cgroup": None,
                          "structural_unavailable": True}
    return table
