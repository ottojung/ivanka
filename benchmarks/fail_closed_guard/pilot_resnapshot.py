"""Bounded complete replacement samples for a transient non-anchor RSS gap.

A failed sample contributes no RSS. A fresh sample must reprove the exact
anchor and measure every current member; no missing live process is silently
omitted, and a reused PID or structural ambiguity still fails closed.
"""
from . import startup, tree
from .errors import GuardExceeded

LIMIT = 3


def transient(record):
    """Never call a disappearance an exit proof; it permits only resampling."""
    state = record.get("state")
    status = record.get("status_error")
    second = record.get("stat_second_error")
    if status not in (None, "FileNotFoundError"):
        return False
    if second not in (None, "FileNotFoundError"):
        return False
    if state in ("R", "S", "D", "I"):
        return True
    # A child first observed in a terminal state may be reaped between
    # its status and second stat reads. Retain the first immutable identity
    # and require a fresh complete roster; do not treat it as zero RSS.
    return (state in tree.EXIT_STATES
            and "FileNotFoundError" in (status, second))


def eligible(exc, table, anchor):
    detail = exc.measurement_detail or {}
    pid = detail.get("pid")
    record = table.get(pid, {})
    if (exc.reason != "measurement_unavailable" or detail.get("scope") != "member"
            or detail.get("record_present") is not True or detail.get("rss_present") is not False
            or type(pid) is not int or pid <= 0 or pid == anchor or record.get("pid") != pid
            or record.get("structural_unavailable") is not False
            or record.get("rss") is not None or not transient(record)
            or type(record.get("starttime")) is not int or record["starttime"] <= 0
            or type(record.get("pid_ns")) is not int or record["pid_ns"] <= 0
            or type(record.get("ppid")) is not int
            or record.get("stat_first_error") is not None):
        return None
    return pid, (record["starttime"], record["pid_ns"])


def retry(binding, table, exc, *, snapshot, running, expired, gap):
    """Return a complete replacement sample, or None for normal fail-closed handling."""
    anchor = binding.get("pid")
    member = eligible(exc, table, anchor)
    if member is None:
        return None
    seen = dict([member])
    record = {"attempts": 0, "resolved": False, "limit": LIMIT}
    gap["complete_resnapshot"] = record
    for _ in range(LIMIT):
        if expired():
            raise GuardExceeded("wall_limit")
        if not running():
            return None
        record["attempts"] += 1
        fresh = snapshot()
        if expired():
            raise GuardExceeded("wall_limit")
        pid = startup.locate(binding, fresh, bound_pid=anchor)
        if pid != anchor:
            raise GuardExceeded("identity_lost")
        for missing, identity in seen.items():
            if missing in fresh:
                observed = fresh[missing]
                if ((observed.get("starttime"), observed.get("pid_ns")) != identity
                        or observed.get("pid") != missing
                        or observed.get("structural_unavailable") is not False):
                    raise GuardExceeded("identity_lost")
        group = tree.members(fresh, pid, binding["fingerprint"])
        if any(m in fresh and m not in group for m in seen):
            raise GuardExceeded("measurement_unavailable")
        try:
            used = tree.rss_bytes(fresh, group, anchor_pid=pid)
        except GuardExceeded as later:
            member = eligible(later, fresh, anchor)
            if member is None:
                raise
            seen[member[0]] = member[1]
            continue
        if expired():
            raise GuardExceeded("wall_limit")
        record.update(resolved=True, fresh_members=len(group),
                      previous_gap_members=len(seen), absent_in_fresh=sum(p not in fresh for p in seen))
        return fresh, group, used
    return None
