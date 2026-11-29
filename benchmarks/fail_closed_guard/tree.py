"""Namespace-complete membership and conservative RSS summation."""
from .errors import GuardExceeded


def descendants(table, root):
    members = {root}
    while True:
        extra = {pid for pid, record in table.items()
                 if record.get("ppid") in members and pid not in members}
        if not extra:
            return members
        members |= extra


def members(table, anchor_pid, finger=None):
    """Same-PID-namespace UNION PPID descendants of the bound init task.

    A child whose VmRSS was unreadable keeps its structural identity from
    ``proc.snapshot`` (ppid/starttime/pid_ns) and therefore remains in this
    set; ``rss_bytes`` then fails closed rather than hiding its RSS from the
    sum. A task whose structural identity could not be read at all cannot be
    excluded when it shares the bound container's cgroup, so that case fails
    closed too -- unrelated host processes (different cgroup) are ignored.
    """
    if anchor_pid not in table:
        raise GuardExceeded("identity_lost")
    anchor = table[anchor_pid]
    namespace = anchor.get("pid_ns")
    if namespace is None:
        raise GuardExceeded("measurement_unavailable")
    same_ns = {pid for pid, record in table.items()
               if record.get("pid_ns") == namespace}
    group = same_ns | descendants(table, anchor_pid)
    anchor_cgroup = anchor.get("cgroup")
    if anchor_cgroup:
        for pid, record in table.items():
            if pid in group or not record.get("structural_unavailable"):
                continue
            if record.get("cgroup") == anchor_cgroup:
                raise GuardExceeded("measurement_unavailable")
    return group


# Kernel task states that prove a sampled child has already exited. Only these
# may be dropped from a build sample; a live task with an unreadable VmRSS is
# still a null observation and must fail closed.
EXIT_STATES = frozenset(("Z", "X", "x"))


def rss_bytes(table, pids, *, allow_exited=False):
    """Conservative sum: one unreadable/null RSS makes the whole sample null.

    ``allow_exited`` is for the build-only launcher-tree sampler. A child that
    exited between the ``stat`` and ``status`` reads can leave a readable
    structural record with a null VmRSS and an explicit kernel exit state; that
    record contributes no resident memory and is skipped. A live process with
    an unreadable VmRSS, an unknown state or a missing structural record still
    raises ``measurement_unavailable``. Pilots never enable this exception.
    """
    values = []
    for pid in pids:
        record = table.get(pid)
        if record is None:
            continue
        value = record.get("rss")
        if value is None:
            if allow_exited and record.get("state") in EXIT_STATES:
                continue
            raise GuardExceeded("measurement_unavailable")
        values.append(value)
    if not values:
        raise GuardExceeded("measurement_unavailable")
    return sum(values)
