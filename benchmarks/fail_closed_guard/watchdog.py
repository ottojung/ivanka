"""Independent watchdog over every durable lease in the project root.

The controller owns each arm; this module owns only observation and the
fail-closed consequence. It discovers active leases from the append-only
journal, verifies the exact CID in the pinned store, reads the controller
heartbeat and a bounded process tree, and records immutable evidence of any
action it takes. It never signals a PID, never chooses a container by name or
listing order, and never writes a benchmark receipt.
"""
import fcntl
import hashlib
import json
import math
import os
import re
import stat
import time
from pathlib import Path

from . import (binding, build, heartbeat, identity, lease, orphans, proc,
               pilot_resnapshot, startup, store, teardown, tree)
from .errors import GuardExceeded, TeardownError

SCHEMA = "ivanka.watchdog-evidence.v1"
HEARTBEAT_SCHEMA = heartbeat.SCHEMA
EVIDENCE_NAME = ".watchdog-evidence.jsonl"

# The policy ceiling is 4 GiB. The enforced arm budget stays the stricter
# decimal 4e9 bytes; the upper bound is never raised to the ceiling.
RSS_UPPER_BOUND = 4 * 1024 ** 3
RSS_LIMIT = 4_000_000_000
DEFAULT_WALL_SECONDS = 2400
DEFAULT_INTERVAL = 0.5
DEFAULT_HEARTBEAT_MAX_AGE = heartbeat.ALIVE_MAX_AGE
# A cidfile can appear before the controller publishes the bound fingerprint
# or even updates its heartbeat CID. This grace is bounded by durable
# acquisition, a fresh live controller heartbeat, and exact-CID inspection in
# the pinned store; it never extends the arm wall deadline.
DEFAULT_STARTUP_BIND_GRACE = 120.0
# A clean refusal of an unsupported lease is not a failure of the observer.
# Keeping readiness intact lets admission name the unsupported mode itself.
READINESS_PRESERVING_REASONS = frozenset({"unsupported_lease"})

# Distinguishes "the caller did not pre-inspect" from "the exact CID was
# inspected and proved absent". The latter is a verified observation, not an
# omitted step, so it must still take the second-inspect absence path.
_UNSET = object()


def evidence_path(root):
    """Project-owned evidence journal; never supplied by the container."""
    return Path(root) / EVIDENCE_NAME


def append_evidence(root, event):
    """Append a fsynced observation; never rewrite prior journal bytes."""
    from . import journal_append
    payload = (json.dumps(event, sort_keys=True, default=str) + "\n").encode()
    journal_append.append(evidence_path(root), payload)


# Exact observed ENOSPC pattern: a teardown_failed prefix ends at the
# start of cid_source, then a full canonical JSON observation was appended.
# Never discard the prefix or assign it a successful outcome.
_TORN_PREFIX = re.compile(
    r'^\{"action": "teardown_failed", "at_utc": ([0-9]+(?:\.[0-9]+)?), '
    r'"cid": "([0-9a-f]{64})", "cid_')


def _recover_torn_teardown(root, line):
    match = _TORN_PREFIX.match(line)
    if match is None:
        raise GuardExceeded("journal_unreadable")
    at, cid = float(match.group(1)), match.group(2)
    try:
        following = json.loads(line[match.end():])
    except ValueError as exc:
        raise GuardExceeded("journal_unreadable") from exc
    if (not math.isfinite(at) or not isinstance(following, dict)
            or following.get("schema") != SCHEMA
            or json.dumps(following, sort_keys=True, default=str) != line[match.end():]):
        raise GuardExceeded("journal_unreadable")
    # Bind the incomplete observation to precisely one historical pilot
    # lease. Only an exact, subsequently reconciled CID is eligible; no
    # copy-overlay, live, ambiguous or unknown lease can be recovered.
    events = lease.events(root)
    identities = {event.get("lease") or event.get("lease_id")
                  for event in events if event.get("cid") == cid}
    if len(identities) != 1 or None in identities:
        raise GuardExceeded("journal_unreadable")
    ident = identities.pop()
    scoped = [event for event in events if event.get("lease") == ident]
    active = [event for event in scoped if event.get("state") == "active"
              and event.get("mode") == "pilot" and event.get("cid") == cid]
    closed = lease.latest(scoped).get(ident, {})
    if (not active or closed.get("state") != "reconciled"
            or closed.get("reason") != "proven_absent" or closed.get("cid") != cid
            or not isinstance(closed.get("at_utc"), (float, int))
            or not any(isinstance(event.get("at_utc"), (float, int))
                       and event["at_utc"] <= at <= closed["at_utc"] for event in active)):
        raise GuardExceeded("journal_unreadable")
    interrupted = {"schema": SCHEMA, "worker": ident, "cid": cid,
                   "at_utc": at, "action": "teardown", "result": "fail_closed",
                   "reason": "interrupted_evidence_write",
                   "raw_line_sha256": hashlib.sha256(line.encode()).hexdigest(),
                   "partial_record_sha256": hashlib.sha256(line[:match.end()].encode()).hexdigest(),
                   "recovered_from_partial_write": True}
    return [interrupted, following]


def read_evidence(root):
    """Read validated observations; quarantine only a proven torn interleave.

    The snapshot comes from ``watchdog_frontier.raw_journal``: a reader that
    opened a superseded inode must never report its stale bytes after the
    quarantine replacement, or a later fail-closed teardown would be missed.
    """
    from . import watchdog_frontier
    raw = watchdog_frontier.raw_journal(root)
    try:
        lines = raw.decode("utf-8").splitlines()
    except UnicodeDecodeError as exc:
        # The journal is UTF-8. Foreign bytes are journal damage, not a
        # decoder crash each caller would have to classify separately.
        raise GuardExceeded("journal_unreadable") from exc
    table = []
    events = None
    for line in lines:
        if not line.strip():
            continue
        try:
            event = json.loads(line)
        except ValueError:
            # One shared chained recovery for every torn shape: the legacy
            # teardown_failed ENOSPC prefix, the historical fail-closed
            # prefix, and quarantined truncated-prefix interleaves. Unknown
            # damage still fails closed; quarantined fragments return as
            # explicit fail-closed markers, never successes.
            if events is None:
                events = lease.events(root)
            table.extend(watchdog_frontier.recover(
                root, line.encode("utf-8"), events, _recover_torn_teardown))
            continue
        if not isinstance(event, dict) or event.get("schema") != SCHEMA:
            raise GuardExceeded("journal_unreadable")
        table.append(event)
    return table


def read_evidence_for_lease(root, ident):
    """Preserve strict legacy readback; verify any new acquisition frontier."""
    from . import watchdog_frontier
    return watchdog_frontier.read_bound(root, ident, events=lease.events(root),
        strict_reader=read_evidence, legacy_recover=_recover_torn_teardown)


pin_env = store.pin_env
verify_namespace = store.verify_namespace


def read_heartbeat(path, *, monotonic=None,
                   max_age=DEFAULT_HEARTBEAT_MAX_AGE, worker=None):
    """Read a heartbeat; malformed, future, non-finite or stale ages fail."""
    clock = monotonic if monotonic is not None else time.monotonic
    target = Path(path)
    if target.is_symlink() or (target.exists() and not target.is_file()):
        raise GuardExceeded("heartbeat_unreadable")
    if not target.exists():
        raise GuardExceeded("heartbeat_missing")
    try:
        # Admission validates peer heartbeats through this reader, so it
        # shares the bounded, identity-bracketed record read instead of
        # allocating a foreign or damaged file without bound. Oversized,
        # replaced or unreadable shapes stay one heartbeat refusal; a
        # deeply nested record is damage, not a decoder crash.
        lines = heartbeat.read_record(target).decode("utf-8").splitlines()
        event = json.loads(lines[-1])
    except GuardExceeded as exc:
        raise GuardExceeded("heartbeat_unreadable") from exc
    except (OSError, ValueError, IndexError, RecursionError) as exc:
        raise GuardExceeded("heartbeat_unreadable") from exc
    finger = event.get("fingerprint") if isinstance(event, dict) else None
    pid = event.get("pid") if isinstance(event, dict) else None
    if (not isinstance(event, dict) or event.get("schema") != HEARTBEAT_SCHEMA
            or (worker is not None and event.get("lease") != str(worker))
            or not isinstance(pid, int) or pid <= 0
            or not isinstance(finger, list) or len(finger) < 2):
        raise GuardExceeded("heartbeat_unreadable")
    try:
        at = float(event["at_monotonic"])
    except (KeyError, TypeError, ValueError) as exc:
        raise GuardExceeded("heartbeat_unreadable") from exc
    age = clock() - at
    if not math.isfinite(at) or not math.isfinite(age) or age < 0:
        raise GuardExceeded("heartbeat_unreadable")
    if age > max_age:
        raise GuardExceeded("heartbeat_stale")
    return {"lease": event.get("lease"), "pid": pid,
            "fingerprint": tuple(finger),
            "cmdline_sha": event.get("cmdline_sha"), "cid": event.get("cid"),
            "age_seconds": age}


def observe_controller(heartbeat_record, table):
    """Confirm the heartbeat still belongs to a live process with that identity."""
    finger = heartbeat_record["fingerprint"]
    bound = {"pid": heartbeat_record["pid"], "fingerprint": list(finger),
             "starttime": finger[0], "pid_ns": finger[1],
             "cmdline_sha": heartbeat_record.get("cmdline_sha"),
             "stable": len(finger) == 2}
    if bound["stable"]:
        pid = startup.locate(bound, table, bound_pid=heartbeat_record["pid"])
    else:
        pid = identity.locate(tuple(finger), table,
                              bound_pid=heartbeat_record["pid"])
    return {"pid": pid, "identity": startup.observation(bound, table)}


def discover_workers(root):
    """Every active lease is supervised; ids are never pinned by an operator."""
    current = lease.latest(lease.events(root))
    return sorted(worker for worker, event in current.items()
                  if event.get("state") == "active")


def bound_from_lease(root, worker, env):
    """Resolve the exact CID from a durable lease or its trusted cidfile.

    A cidfile recorded in an active lease may appear after its owner dies. It
    is read only from the project-owned lease path, never discovered by
    listing containers. The resulting CID is still verified in the pinned
    store before any action is taken.
    """
    current = lease.latest(lease.events(root)).get(str(worker))
    if current is None:
        return {"state": "absent"}
    state = current.get("state")
    if state in lease.CLOSED:
        return {"state": "released", "cid": current.get("cid")}
    if state == "active" and current.get("mode") == "copy_overlay":
        start = current.get("at_utc")
        if not isinstance(start, (int, float)) or not math.isfinite(start):
            raise GuardExceeded("invalid_lease")
        pid, pgid = current.get("pid"), current.get("pgid")
        finger = current.get("fingerprint")
        if (isinstance(pid, int) and pid > 0 and pgid == pid
                and isinstance(finger, (list, tuple)) and len(finger) >= 2):
            return {"state": "bound_group", "mode": "copy_overlay",
                    "pid": pid, "pgid": pgid, "fingerprint": finger,
                    "stable": len(finger) == 2,
                    "plan_sha256": current.get("plan_sha256"),
                    "graphroot": current.get("graphroot"),
                    "baseline_ids": current.get("baseline_ids") or [],
                    "base_image": current.get("base_image"),
                    "base_layers": current.get("base_layers") or [],
                    "durable_start": start}
        # A crash before the post-spawn group bind owns no process yet; the
        # active lease still blocks admission until an owner reconciles it.
        return {"state": "pending_group", "mode": "copy_overlay",
                "durable_start": start}
    if state != "active" or current.get("mode") != "pilot":
        return {"state": "unsupported"}
    start = current.get("at_utc")
    if not isinstance(start, (int, float)) or not math.isfinite(start):
        raise GuardExceeded("invalid_lease")
    cid = current.get("cid")
    source = "journal"
    if cid is None and current.get("cidfile"):
        try:
            cid = binding.read_cid(current["cidfile"])
        except GuardExceeded:
            cid = None
        source = "cidfile" if cid is not None else None
    if cid is None:
        return {"state": "pending", "cidfile": current.get("cidfile"),
                "durable_start": start, "cid_source": None}
    if not isinstance(cid, str) or not binding.CID.fullmatch(cid):
        raise GuardExceeded("invalid_lease")
    finger = current.get("fingerprint")
    bound = {"state": "bound", "cid": cid, "pid": current.get("pid"),
             "fingerprint": finger, "cidfile": current.get("cidfile"),
             "cid_source": source, "durable_start": start}
    if isinstance(finger, (list, tuple)) and len(finger) >= 2:
        bound["stable"] = len(finger) == 2
    return bound


def _group_anchor(bound, pid):
    finger = bound["fingerprint"]
    return {"pid": pid, "fingerprint": list(finger),
            "starttime": finger[0], "pid_ns": finger[1],
            "cmdline_sha": finger[2] if len(finger) > 2 else None,
            "stable": bound.get("stable", len(finger) == 2)}


def group_still_owned(bound, table):
    """True only when the exact bound leader and group are still live."""
    try:
        verify_group_bound(bound, table)
        return True
    except GuardExceeded:
        return False


def group_absent(bound, table):
    """True when neither the bound kernel identity nor its PGID remain."""
    identity_keys = tuple(bound["fingerprint"][:2])
    for record in table.values():
        if ((record.get("starttime"), record.get("pid_ns")) == identity_keys
                or record.get("pgid") == bound.get("pgid")):
            return False
    return True


def _quiesced_member(record):
    """True only for a stat-proven zombie with valid structural facts.

    A quiescent zombie is no longer runnable. Positive RSS, an unreadable or
    unknown state, or missing structural identity make the member ambiguous and
    must fail closed.
    """
    if record.get("structural_unavailable"):
        return False
    state = record.get("state")
    if state != "Z":
        return False
    if any(record.get(key) is None for key in ("starttime", "pid_ns", "pgid")):
        return False
    rss = record.get("rss")
    return rss is None or (isinstance(rss, int) and rss == 0)


def group_quiesced(bound, table):
    """True when the bound group has no live/runnable members.

    After natural completion a descendant may remain as a kernel-verified zombie
    (state Z) with the original PGID. That member is quiescent, not reaped; the
    proof accepts it only when every member of the exact bound PGID is a proven
    zombie with valid structural facts and no positive RSS. Membership is by the
    bound PGID alone: a process that merely shares the leader's starttime and
    PID-namespace tick but sits in a different PGID is unrelated and must never
    be treated as bound. Any live, unreadable, unknown, reused-leader, ambiguous,
    positive-RSS zombie or escaped live descendant fails closed.
    """
    identity_keys = tuple(bound["fingerprint"][:2])
    pgid = bound.get("pgid")
    bound_pid = bound.get("pid")
    # Bind members by the exact PGID, never by the leader's starttime tick. A
    # same-tick process in another PGID is neither a bound member nor exempt
    # from any check merely because it shares the leader's immutable identity.
    members = [(pid, record) for pid, record in table.items()
               if record.get("pgid") == pgid]
    if any(record.get("structural_unavailable") for _, record in members):
        return False
    if not members:
        return False
    # The leader is located by its exact bound PID plus immutable kernel facts,
    # never by starttime alone: unrelated processes can share a starttime tick.
    # It may be absent (reaped) or present as a quiescent zombie.
    leader = table.get(bound_pid)
    if leader is not None:
        if ((leader.get("starttime"), leader.get("pid_ns")) != identity_keys
                or leader.get("pgid") != pgid
                or not _quiesced_member(leader)):
            return False
    for pid, record in members:
        # Only the exact bound PID was validated above. Every other member of
        # the bound PGID must independently prove it is a quiescent zombie,
        # including any same-tick sibling that the old tick-based skip ignored.
        if pid == bound_pid:
            continue
        if record.get("pgid") != pgid:
            return False
        if not _quiesced_member(record):
            return False
    # Descendants of a quiescent group cannot be live; a live or ambiguous
    # process reparented outside the PGID is an escaped descendant.
    member_pids = {pid for pid, _ in members}
    descendants = set(tree.descendants(table, bound_pid))
    for pid, record in table.items():
        if pid in member_pids:
            continue
        if pid in descendants or record.get("ppid") == bound_pid:
            if record.get("structural_unavailable"):
                return False
            if not _quiesced_member(record):
                return False
    # Explicitly a quiescence proof: no reaping is claimed and no absence is
    # asserted for the still-visible zombie PIDs/PGID.
    return {"quiescent": True, "quiescent_zombies": len(members)}


def group_absence_proven(bound, table):
    """True only when a trustworthy snapshot proves the exact group is gone.

    An unreadable /proc record leaves the bound group's fate unknown, so a
    partial snapshot cannot prove absence. This is the proof consumed by group
    teardown, including the case where a fast COPY-only helper exited on its
    own before its stop callback ran.

    A record whose namespace file is unreadable but whose stat names another
    process group and another PID cannot be a member: process-group
    membership is the stat field itself.  Inside a user namespace (the
    storage runner) every process outside it has an unreadable
    ``/proc/PID/ns/pid``, so counting those would make a natural exit
    unprovable there.  A record with an unknown process group, or one that
    names the bound group or PID, still fails closed.
    """
    if any(item.get("structural_unavailable") and _possible_member(bound, item)
           for item in table.values()):
        return False
    return group_absent(bound, table)


def _possible_member(bound, record):
    pgid = record.get("pgid")
    return (pgid is None or pgid == bound.get("pgid")
            or record.get("pid") is None or record.get("pid") == bound.get("pid"))


def verify_group_bound(bound, table):
    """Verify the exact session leader and its process group, never a reused PID."""
    finger = bound["fingerprint"]
    anchor = _group_anchor(bound, bound["pid"])
    if anchor["stable"]:
        pid = startup.locate(anchor, table, bound_pid=bound["pid"])
    else:
        pid = identity.locate(tuple(finger), table, bound_pid=bound["pid"])
    record = table[pid]
    pgid = record.get("pgid")
    if pgid is None:
        raise GuardExceeded("measurement_unavailable")
    if pgid != bound["pgid"] or bound["pgid"] != bound["pid"]:
        raise GuardExceeded("identity_lost")
    members = {member for member, item in table.items()
               if item.get("pgid") == pgid}
    members.update(tree.descendants(table, pid))
    return {"pid": pid, "pgid": pgid,
            "rss": tree.rss_bytes(table, members, anchor_pid=pid), "members": len(members),
            "identity": startup.observation(anchor, table)}


def verify_bound(bound, env, table, *, heartbeat_record=None, wall=None,
                 startup_bind_grace=DEFAULT_STARTUP_BIND_GRACE,
                 controller_live=False, first_pid=_UNSET,
                 resample=None, expired=None):
    """Re-inspect the exact CID in the pinned store and measure its tree.

    ``check_once`` inspects the exact CID *before* it samples ``table`` and
    passes that result as ``first_pid``. This function then re-inspects the
    same CID before measuring or permitting a pending bind: a different PID is
    terminal identity drift. Neither form of pending bind (published or
    unpublished heartbeat CID) outlives the bounded durable-start grace.
    Direct callers that do not supply ``first_pid`` keep the legacy
    single-inspect behaviour.

    A cidfile can appear before the controller publishes the bound fingerprint
    or updates its heartbeat CID from None. While the controller heartbeat is
    fresh/live, the exact CID still resolves to the same PID, and the arm is
    within a bounded startup grace from durable acquisition, that is a healthy
    bind in progress, not an orphan: observe it without teardown. A dead/expired
    heartbeat never reaches this branch (check_once fails closed first) and a
    heartbeat naming a different CID is identity_lost, so pending_bind cannot
    mask an orphan.

    A naturally exited or already removed CID is not a breach: a live controller
    is allowed to finalize its own natural completion. Absence is accepted only
    on two consecutive exact-CID inspections while a freshly verified, matching
    live controller is present; a PID that was live at the first inspection
    needs a third inspection proving it did not reappear or drift. No receipt
    or lease is released by this observation. Malformed or mismatched inspect
    output is a verification failure, never an absence, and a dead, foreign or
    uncertain controller with an absent CID still fails closed.
    """
    if bound.get("state") == "bound_group":
        return verify_group_bound(bound, table)
    cid = bound["cid"]
    if not isinstance(cid, str) or not binding.CID.fullmatch(cid):
        raise GuardExceeded("binding_unavailable")
    diagnosis = None
    absence_inspections = 2

    def fail(reason):
        exc = GuardExceeded(reason)
        if diagnosis is not None:
            exc.sample_diagnostic = diagnosis
        raise exc

    if first_pid is _UNSET:
        pid = binding.inspect_pid_if_live(cid, env)
    else:
        pid = first_pid
        # The sample was taken after `first_pid`, so this is the same CID's
        # second inspection: nothing may be measured or granted grace unless
        # it still names the identical init PID.
        second = binding.inspect_pid_if_live(cid, env)
        diagnosis = {"sample_after_inspect": True, "first_pid": pid,
                     "second_pid": second}

        if pid is None:
            if second is not None:
                fail("binding_unavailable")  # absence then reappearance
        elif second is None:
            # A PID that was live at the first inspection may have exited in
            # between. Accept it as natural exit only for a matching, freshly
            # verified live controller and only after a third inspection
            # proves two consecutive absences with no reappearance or drift.
            if not (controller_live and heartbeat_record is not None
                    and heartbeat_record.get("cid") == cid):
                fail("binding_unavailable")
            third = binding.inspect_pid_if_live(cid, env)
            diagnosis["third_pid"] = third
            diagnosis["natural_exit_after_live"] = True
            if third is not None:
                fail("identity_lost" if third != pid
                     else "binding_unavailable")
            pid = None
            absence_inspections = 3
        elif second != pid:
            fail("identity_lost")
    if pid is None:
        if not controller_live:
            fail("binding_unavailable")
        if first_pid is _UNSET and binding.inspect_pid_if_live(cid, env) is not None:
            fail("binding_unavailable")
        absence = {"observed_absent": True, "method": "exact_cid_inspect"}
        if diagnosis is not None:
            absence["inspections"] = absence_inspections
        observed = {"state": "natural_exit", "pid": None, "rss": None,
                    "members": 0, "identity": None, "absence_proof": absence}
        if diagnosis is not None:
            observed["sample_diagnostic"] = diagnosis
        return observed
    if bound.get("pid") is not None and int(bound["pid"]) != pid:
        fail("identity_lost")
    finger = bound.get("fingerprint")
    if not isinstance(finger, (list, tuple)) or len(finger) < 2:
        beat_cid = (heartbeat_record.get("cid")
                    if heartbeat_record is not None else None)
        cid_match = beat_cid == cid
        cid_unpublished = (beat_cid is None and heartbeat_record is not None)
        # Both published and unpublished CID binds share the same finite
        # durable-start grace; neither may wait indefinitely for a fingerprint.
        start = bound.get("durable_start")
        clock = wall if wall is not None else time.time
        within_grace = (isinstance(start, (int, float)) and math.isfinite(start)
                        and clock() - start <= startup_bind_grace)
        if (controller_live and heartbeat_record is not None
                and (cid_match or cid_unpublished) and within_grace
                and pid in table):
            observed = {"state": "pending_bind", "pid": pid, "rss": None,
                        "members": 0, "identity": None,
                        "pending_reason": ("heartbeat_cid_match"
                                           if cid_match
                                           else "startup_bind_grace")}
            if diagnosis is not None:
                observed["sample_diagnostic"] = diagnosis
            return observed
        fail("binding_unavailable")
    if bound.get("stable"):
        anchor = {"pid": pid, "fingerprint": list(finger),
                  "starttime": finger[0], "pid_ns": finger[1],
                  "cmdline_sha": bound.get("cmdline_sha"), "stable": True}
        observation = startup.observation(anchor, table)
        try:
            found = startup.locate(anchor, table, bound_pid=pid)
        except GuardExceeded as exc:
            exc.identity_observation = observation
            if diagnosis is not None:
                exc.sample_diagnostic = diagnosis
            raise
    else:
        try:
            found = identity.locate(tuple(finger), table, bound_pid=pid)
        except GuardExceeded as exc:
            if diagnosis is not None:
                exc.sample_diagnostic = diagnosis
            raise
        observation = None
    group = tree.members(table, found, tuple(finger))
    try:
        used = tree.rss_bytes(table, group, anchor_pid=found)
    except GuardExceeded as exc:
        if not (bound.get("stable") and controller_live and diagnosis is not None
                and resample is not None and expired is not None):
            raise
        gap = {}

        def same_cid():
            current = binding.inspect_pid_if_live(cid, env)
            if current is None:
                return False
            if current != found:
                fail("identity_lost")
            return True

        def fresh():
            replacement = resample()
            if not same_cid():
                fail("binding_unavailable")
            return replacement

        try:
            replacement = pilot_resnapshot.retry(
                anchor, table, exc, snapshot=fresh, running=same_cid,
                expired=expired, gap=gap)
        except GuardExceeded as failure:
            diagnosis.update(gap)
            failure.sample_diagnostic = diagnosis
            raise
        diagnosis.update(gap)
        if replacement is None:
            exc.sample_diagnostic = diagnosis
            raise
        table, group, used = replacement
        observation = startup.observation(anchor, table)
    observed = {"pid": found, "rss": used,
                "members": len(group), "identity": observation}
    if diagnosis is not None:
        observed["sample_diagnostic"] = diagnosis
    return observed


# Available-space gating removed by Founder Intent 018. Benchmark execution
# and admission paths must not query filesystem capacity.


def teardown_if_owned(root, worker, cid, env, *, stop=None,
                      before_teardown=None):
    """Re-resolve ownership immediately before CID-only teardown.

    ``before_teardown`` persists the already-made fail-closed decision while
    ownership is still held, so a teardown/receipt race cannot erase it. It is
    called only after ownership is re-proven and before the destructive action.
    """
    current = bound_from_lease(root, worker, env)
    if current.get("state") != "bound" or current.get("cid") != cid:
        return {"action": "release_raced", "cid": cid, "teardown": None}
    if before_teardown is not None:
        before_teardown()
    terminate = stop if stop is not None else (
        lambda value: teardown.stop_verified_cid(env, value))
    try:
        proof = terminate(cid)
    except Exception as exc:
        return {"action": "teardown_failed", "cid": cid, "teardown": None,
                "teardown_error": str(exc)[:320]}
    return {"action": "teardown", "cid": cid, "teardown": proof}


def group_callbacks(bound):
    """Conservative proof callbacks for an exact bound process group."""
    return (lambda _pgid, table: group_still_owned(bound, table),
            lambda _pgid, table: group_absence_proven(bound, table))


def teardown_group_if_owned(root, worker, bound, env, *, stop=None,
                            cleanup=None, before_teardown=None,
                            snapshot=None):
    """Re-resolve group ownership before stopping it and reclaiming orphans."""
    current = bound_from_lease(root, worker, env)
    pgid = bound.get("pgid")
    if (current.get("state") != "bound_group"
            or current.get("pgid") != pgid
            or current.get("fingerprint") != bound.get("fingerprint")):
        return {"action": "release_raced", "cid": None, "teardown": None}
    if before_teardown is not None:
        before_teardown()
    verify, absent = group_callbacks(bound)
    take = snapshot if snapshot is not None else proc.snapshot
    terminate = stop if stop is not None else (
        lambda value: build.stop_group_by_id(value, snapshot=take,
                                              verify=verify, absent=absent))
    reclaim = cleanup if cleanup is not None else (
        lambda: orphans.reclaim_owned(
            env, graphroot_of(bound), bound.get("baseline_ids") or {},
            expected_base=bound.get("base_image"),
            base_layers=bound.get("base_layers") or [],
            command_fn=binding.command))
    try:
        proof = terminate(pgid)
        if reclaim is not None:
            proof["orphan_cleanup"] = reclaim()
    except Exception as exc:
        return {"action": "teardown_failed", "cid": None, "teardown": None,
                "teardown_error": str(exc)[:320]}
    return {"action": "teardown", "cid": None, "teardown": proof}


def graphroot_of(bound):
    """Pinned graphroot carried by a group lease, never inferred."""
    value = bound.get("graphroot")
    if not isinstance(value, str) or not value:
        raise GuardExceeded("binding_unavailable")
    return value


def _evidence(root, worker, *, reason, result, bound, observations, action,
              rss_limit):
    return {
        "schema": SCHEMA,
        "at_utc": time.time(),
        "worker": str(worker),
        "lease_state": bound.get("state"),
        "cid": bound.get("cid"),
        "process_group": bound.get("pgid"),
        "cid_source": bound.get("cid_source"),
        "durable_start": bound.get("durable_start"),
        "reason": reason,
        "result": result,
        "action": action["action"],
        "teardown": action.get("teardown"),
        "teardown_error": action.get("teardown_error"),
        "observations": observations,
        "rss_limit_bytes": rss_limit,
        "rss_upper_bound_bytes": RSS_UPPER_BOUND,
        "enforcement": "userspace_observed",
        "kernel_enforcement": False,
    }


def append_group_evidence(root, worker, *, reason, result, proof, observations=None):
    """Record a process-group teardown decision before any lease is closed."""
    event = _evidence(
        root, worker, reason=reason, result=result,
        bound={"state": "bound_group", "pgid": proof.get("process_group")},
        observations=observations or {},
        action={"action": "teardown", "cid": None, "teardown": proof},
        rss_limit=RSS_LIMIT)
    append_evidence(root, event)
    return event


def blocked_evidence(root, worker, reason, detail=None):
    """Record a blocked admission without ever claiming a successful outcome."""
    event = _evidence(root, worker, reason=reason, result="fail_closed",
                      bound={"state": "absent"},
                      observations={"detail": detail},
                      action={"action": "none", "cid": None, "teardown": None},
                      rss_limit=RSS_LIMIT)
    append_evidence(root, event)
    return event


def _valid_closed_pilot_proof(proof, cid):
    if teardown.valid_proof(proof, cid):
        return True
    # Ordinary PX releases carry pilot_container_id rather than cid.
    # A new authoritative exact-CID absence check is still mandatory.
    return (isinstance(proof, dict) and proof.get("pilot_container_id") == cid
            and proof.get("fresh_absence_check") is True
            and type(proof.get("container_removed")) is bool
            and proof.get("kernel_enforcement") is False)


def released_pilot_proof(root, worker, cid, env):
    """Resolve a discovery/observation race only with a proven closed pilot.

    A worker discovered as active can complete its exact-CID teardown and
    release before bound_from_lease reads the journal. Do not treat that
    legitimate close as an invalid lease. Missing proof, a live container,
    an owner/CID mismatch or a reactivated identity remains fail-closed.
    No new lease or benchmark result is created here.
    """
    if not isinstance(cid, str) or not binding.CID.fullmatch(cid):
        return False
    ident = str(worker)
    table = lease.events(root)
    closed = lease.latest(table).get(ident)
    if (not closed or closed.get("state") not in lease.CLOSED
            or closed.get("cid") != cid
            or not _valid_closed_pilot_proof(closed.get("proof"), cid)):
        return False
    active = next((e for e in reversed(table)
                   if e.get("lease") == ident and e.get("state") == "active"), None)
    if (not active or active.get("mode") != "pilot"
            or lease._owner_of(active) != lease._owner_of(closed)
            or active.get("cid") != cid):
        return False
    if teardown._inspected(env, cid) is not False:
        return False
    return lease.latest(lease.events(root)).get(ident) == closed



def released_copy_proof(root, worker, env, graphroot, snapshot):
    """Resolve only the exact, clean, naturally exited COPY discovery race.

    No signal, reclaim, lease change or readiness grant. A non-empty store
    baseline or any cleanup removal stays outside this narrow proof path.
    Earlier fail-closed observations remain valid and are never rewritten.
    """
    ident = str(worker)
    events = lease.events(root)
    scoped = [e for e in events if e.get("lease") == ident]
    if len(scoped) != 3:
        return False
    acquire, bound, closed = scoped
    if (any(lease._owner_of(e) != ident or e.get("cid") is not None for e in scoped)
            or acquire.get("state") != "active" or acquire.get("mode") != "copy_overlay"
            or acquire.get("pid") is not None or acquire.get("helper") is True
            or bound.get("state") != "active" or bound.get("mode") != "copy_overlay"
            or bound.get("helper") is not True or closed.get("state") != "released"
            or lease.latest(events).get(ident) != closed):
        return False
    start, end = acquire.get("at_utc"), closed.get("at_utc")
    pid, finger = bound.get("pid"), bound.get("fingerprint")
    if (type(start) not in (int, float) or type(end) not in (int, float)
            or not math.isfinite(start) or not math.isfinite(end) or end < start
            or bound.get("at_utc") != start
            or type(pid) is not int or pid <= 0 or bound.get("pgid") != pid
            or not isinstance(finger, list) or len(finger) not in (2, 3)
            or any(type(v) is not int or v <= 0 for v in finger[:2])
            or len(finger) == 3 and not binding.CID.fullmatch(str(finger[2]))):
        return False
    base, plan, conf_sha = (bound.get(k) for k in
                            ("base_image", "plan_sha256", "storage_conf_sha256"))
    layers = bound.get("base_layers")
    if (any(not isinstance(v, str) or not binding.CID.fullmatch(v)
            for v in (base, plan, conf_sha))
            or not isinstance(layers, list) or not layers
            or any(not isinstance(v, str) or not binding.CID.fullmatch(v) for v in layers)
            or bound.get("graphroot") != str(graphroot) or bound.get("baseline_ids") != []):
        return False
    proof = closed.get("proof")
    if (not isinstance(proof, dict) or proof.get("process_group") != pid
            or proof.get("method") != "verified_exact_group"
            or proof.get("pre_exited") is not True or proof.get("stopped") is not True
            or proof.get("kernel_enforcement") is not False):
        return False
    cleanup = proof.get("orphan_cleanup")
    if (not isinstance(cleanup, dict) or cleanup.get("method") != "exact_full_id_base_proof"
            or cleanup.get("graphroot") != str(graphroot) or cleanup.get("expected_base") != base
            or cleanup.get("expected_name") != orphans.base_working_name(base)
            or cleanup.get("baseline_ids") != [] or cleanup.get("removed") != []
            or cleanup.get("fresh_absence_check") is not True
            or cleanup.get("kernel_enforcement") is not False):
        return False
    try:
        conf = Path(env.get("CONTAINERS_STORAGE_CONF", ""))
        if conf.is_symlink() or not conf.is_file() or hashlib.sha256(conf.read_bytes()).hexdigest() != conf_sha:
            return False
        table = snapshot()
        if pid in table or not group_absence_proven(bound, table):
            return False
        # Fresh read-only observation of the exact same empty store namespace.
        if orphans.capture_baseline(env, graphroot) != {}:
            return False
        table = snapshot()
        if pid in table or not group_absence_proven(bound, table):
            return False
    except (GuardExceeded, OSError, ValueError):
        return False
    after = lease.events(root)
    return [e for e in after if e.get("lease") == ident] == scoped and lease.latest(after).get(ident) == closed


def _copy_group_exited(bound, table):
    """The bound COPY group has ended: gone, or only stat-proven zombies left.

    A fast COPY helper exits before its controller reaps it, so for up to one
    controller poll the leader is a zombie of the bound group.  That is the
    same quiescence the teardown proof accepts; a live, unreadable or reused
    member still fails.
    """
    if bound["pid"] not in table:
        return group_absence_proven(bound, table)
    # group_quiesced looks only at records whose stat names the bound group;
    # a record whose group is unknown could be a live member, so it fails here
    # exactly as it fails the absence proof.
    if any(item.get("structural_unavailable") and _possible_member(bound, item)
           for item in table.values()):
        return False
    return group_quiesced(bound, table)


def pending_copy_exit(root, worker, bound, env, graphroot, beat, snapshot, table):
    """Observe a naturally absent COPY group while its controller finalizes.

    This neither verifies a build nor releases a lease or grants readiness.
    The ordinary heartbeat/deadline checks still apply on every next tick.
    """
    if (bound.get("state") != "bound_group" or bound.get("mode") != "copy_overlay"
            or bound.get("graphroot") != str(graphroot) or bound.get("baseline_ids") != []
            or not _copy_group_exited(bound, table)):
        return False
    try:
        if orphans.capture_baseline(env, graphroot) != {}:
            return False
        fresh = snapshot()
        return (_copy_group_exited(bound, fresh)
                and observe_controller(beat, fresh)["pid"] == beat["pid"]
                and bound_from_lease(root, worker, env) == bound)
    except (GuardExceeded, OSError, ValueError):
        return False


def contained_limit(reason, bound, action, namespace_ok):
    """A proven per-container limit enforcement is not observer failure.

    Preserve, never refresh, existing global readiness only for an exact
    wall/RSS-limit decision with authoritative fresh CID absence. Ambiguous
    identity, store failures, process groups and incomplete teardown retain
    the global fail-closed behavior.
    """
    cid = bound.get("cid")
    proof = action.get("teardown")
    return (namespace_ok
            and reason in ("wall_limit", "observed_rss_limit")
            and bound.get("state") == "bound"
            and isinstance(cid, str) and binding.CID.fullmatch(cid) is not None
            and action.get("action") == "teardown" and action.get("cid") == cid
            and teardown.valid_proof(proof, cid)
            and proof.get("method") == "exact_cid_inspect"
            and isinstance(proof.get("absence_proof"), dict)
            and proof["absence_proof"].get("observed_absent") is True)


def check_once(root, worker, *, storage_conf, graphroot, env=None,
               min_free=None, reserve=None,
               rss_limit=RSS_LIMIT, wall_seconds=DEFAULT_WALL_SECONDS,
               max_age=DEFAULT_HEARTBEAT_MAX_AGE, heartbeat_path=None,
               monotonic=None, wall_clock=None, snapshot=None, measure=None,
               stop=None, group_cleanup=None, namespace_cache=None,
               startup_bind_grace=DEFAULT_STARTUP_BIND_GRACE):
    """One independent observation of one active lease.

    The wall deadline comes from the lease's durable start, so restarting the
    watchdog cannot extend an arm. Every fail-closed decision is written to
    the evidence journal before it is raised. For a CID-bound lease the exact
    CID is inspected before the process sample; the same CID/PID is inspected
    again before the sample is used for measurement or a pending bind, so a
    PID issued during startup cannot be mistaken for identity drift or an
    orphan.

    Founder Intent 018: available-space checks are not part of admission or
    enforcement. min_free/reserve/measure are accepted for compatibility and
    ignored.
    """
    del min_free, reserve, measure
    mono = monotonic if monotonic is not None else time.monotonic
    wall = wall_clock if wall_clock is not None else time.time
    take = snapshot if snapshot is not None else proc.snapshot
    if rss_limit <= 0 or wall_seconds <= 0 or max_age <= 0:
        raise GuardExceeded("invalid_config")
    # Policy ceilings are absolute; a caller cannot relax them by injection.
    rss_limit = min(rss_limit, RSS_LIMIT)
    wall_seconds = min(wall_seconds, DEFAULT_WALL_SECONDS)
    pinned = pin_env(env, storage_conf=storage_conf)
    namespace_ok = False
    bound = {"state": "absent"}
    observations = {}
    failure = None
    reason = "observing"
    action = {"action": "none", "cid": None, "teardown": None}
    result = "observing"
    try:
        if heartbeat._namespace_verified(namespace_cache, graphroot, wall()):
            namespace_ok = True
        else:
            namespace_ok = bool(verify_namespace(pinned, graphroot))
            if isinstance(namespace_cache, dict):
                namespace_cache.clear()
                namespace_cache.update({"graphroot": str(graphroot),
                                        "verified_at": wall()})
        bound = bound_from_lease(root, worker, pinned)
        if bound["state"] == "unsupported":
            raise GuardExceeded("unsupported_lease")
        if (namespace_ok and bound["state"] == "released"
                and released_pilot_proof(root, worker, bound.get("cid"), pinned)):
            reason = "lease_released_before_observation"
            # Record a neutral observation, not a successful assembly and
            # not a readiness grant. The next ordinary supervisor tick
            # observes any active workers or advertises clean idle readiness.
            append_evidence(root, _evidence(
                root, worker, reason=reason, result="released", bound=bound,
                observations={"fresh_exact_cid_absence": True},
                action=action, rss_limit=rss_limit))
            return {"schema": SCHEMA, "result": "released", "reason": reason,
                    "worker": str(worker), "cid": bound["cid"],
                    "lease_state": "released", "enforcement": "userspace_observed",
                    "kernel_enforcement": False}

        if (namespace_ok and bound["state"] == "released" and bound.get("cid") is None
                and released_copy_proof(root, worker, pinned, graphroot, take)):
            reason = "copy_lease_released_before_observation"
            event = _evidence(root, worker, reason=reason, result="released", bound=bound,
                              observations={"fresh_exact_group_absence": True,
                                            "fresh_empty_store_baseline": True},
                              action=action, rss_limit=rss_limit)
            append_evidence(root, event)
            return event

        if namespace_ok and bound["state"] == "released" and bound.get("cid") is None:
            from . import parallel_spawn_permit
            conf = Path(storage_conf)
            if (conf.is_file() and not conf.is_symlink()
                    and parallel_spawn_permit.released_proof(root, str(worker),
                        storage_sha=hashlib.sha256(conf.read_bytes()).hexdigest(), graphroot=graphroot)):
                reason = "pre_spawn_lease_released_before_observation"
                event = _evidence(root, worker, reason=reason, result="released", bound=bound,
                                  observations={"spawn_authority_absent": True},
                                  action=action, rss_limit=rss_limit)
                append_evidence(root, event)
                return event

        start = bound.get("durable_start")
        if start is None:
            raise GuardExceeded("invalid_lease")
        if wall() - start >= wall_seconds:
            raise GuardExceeded("wall_limit")
        source = heartbeat_path or heartbeat.path(root, worker)
        if (bound["state"] == "pending_group" and wall() - start < startup_bind_grace
                and not Path(source).exists() and not Path(source).is_symlink()):
            # A COPY lease is acquired before its controller writes the first
            # heartbeat and before any helper is spawned (the helper is spawned
            # only after that heartbeat, and runs only after the bind).  On a
            # slow disk that gap can outlast a watchdog tick.  Nothing runs in
            # it, so it is observed, not failed; the bind grace still bounds it.
            event = _evidence(root, worker, reason="copy_heartbeat_pending",
                              result="observing", bound=bound,
                              observations=observations, action=action,
                              rss_limit=rss_limit)
            append_evidence(root, event)
            return event
        beat = read_heartbeat(source, monotonic=mono, max_age=max_age,
                              worker=worker)
        if (bound.get("cid") is not None and beat.get("cid") is not None
                and beat["cid"] != bound["cid"]):
            raise GuardExceeded("identity_lost")
        observations["heartbeat"] = {
            "pid": beat["pid"], "cid": beat.get("cid"),
            "age_seconds": beat["age_seconds"]}
        # Verify the exact CID before any /proc sample is used for this arm.
        # The sample below must describe the process that inspection attests,
        # not a table captured while the container was still being issued.
        first_pid = _UNSET
        if bound["state"] == "bound":
            try:
                first_pid = binding.inspect_pid_if_live(bound["cid"], pinned)
            except GuardExceeded as exc:
                exc.sample_diagnostic = {
                    "sample_after_inspect": False,
                    "stage": "first_exact_cid_inspect"}
                raise
        table = take()
        observations["controller"] = observe_controller(beat, table)
        controller_live = observations["controller"].get("pid") is not None
        if bound["state"] in ("bound", "bound_group"):
            try:
                kwargs = {}
                if first_pid is not _UNSET:
                    kwargs["first_pid"] = first_pid

                    def resample():
                        fresh = take()
                        # The controller must still be live on the replacement
                        # roster; re-read its heartbeat instead of reusing age.
                        fresh_beat = read_heartbeat(source, monotonic=mono,
                                                    max_age=max_age, worker=worker)
                        if (fresh_beat["pid"] != beat["pid"]
                                or fresh_beat["fingerprint"] != beat["fingerprint"]
                                or fresh_beat.get("cid") != beat.get("cid")):
                            raise GuardExceeded("identity_lost")
                        observe_controller(fresh_beat, fresh)
                        return fresh

                    kwargs["resample"] = resample
                    kwargs["expired"] = lambda: wall() - start >= wall_seconds
                observations["bound"] = verify_bound(
                    bound, pinned, table, heartbeat_record=beat, wall=wall,
                    startup_bind_grace=startup_bind_grace,
                    controller_live=controller_live, **kwargs)
            except GuardExceeded as exc:
                if (namespace_ok and controller_live
                        and exc.reason in ("identity_lost", "measurement_unavailable")
                        and pending_copy_exit(root, worker, bound, pinned, graphroot,
                                              beat, take, table)):
                    event = _evidence(root, worker, reason="copy_group_exit_pending_receipt",
                                      result="observing", bound=bound,
                                      observations={**observations, "fresh_exact_group_absence": True,
                                                    "fresh_empty_store_baseline": True},
                                      action=action, rss_limit=rss_limit)
                    append_evidence(root, event)
                    return event
                if getattr(exc, "identity_observation", None) is not None:
                    observations["bound"] = {
                        "state": "identity_failed",
                        "identity": exc.identity_observation}
                if getattr(exc, "sample_diagnostic", None) is not None:
                    observations["binding_sample"] = exc.sample_diagnostic
                raise
        else:
            observations["bound"] = {"state": bound["state"]}
        used = observations["bound"].get("rss")
        if used is not None and used > rss_limit:
            raise GuardExceeded("observed_rss_limit")
    except GuardExceeded as exc:
        failure = exc
        reason = exc.reason
        result = "fail_closed"
        if getattr(exc, "sample_diagnostic", None) is not None:
            observations.setdefault("binding_sample", exc.sample_diagnostic)
        if exc.measurement_detail is not None:
            observations["measurement_detail"] = exc.measurement_detail
    except Exception as exc:
        # Inspection, journal or fsync failures are not clean observations.
        failure = GuardExceeded("inspection_unavailable")
        failure.__cause__ = exc
        reason = failure.reason
        result = "fail_closed"
    if failure is not None:
        # Persist the real limit/failure decision while ownership is still
        # held and BEFORE the destructive action. A controller writing its
        # receipt during teardown then always finds this evidence; it cannot
        # race ahead of a decision made only after the container was removed.
        decision_event = None

        def persist(hint):
            nonlocal decision_event
            decision_event = _evidence(root, worker, reason=reason, result=result,
                                       bound=bound, observations=observations,
                                       action=hint, rss_limit=rss_limit)
            append_evidence(root, decision_event)

        if namespace_ok and bound.get("state") == "bound":
            action = teardown_if_owned(
                root, worker, bound["cid"], pinned, stop=stop,
                before_teardown=lambda: persist(
                    {"action": "teardown", "cid": bound["cid"],
                     "teardown": None}))
        elif namespace_ok and bound.get("state") == "bound_group":
            action = teardown_group_if_owned(
                root, worker, bound, pinned, stop=stop,
                cleanup=group_cleanup, snapshot=take,
                before_teardown=lambda: persist(
                    {"action": "teardown", "cid": None,
                     "process_group": bound["pgid"], "teardown": None}))
        else:
            action = {"action": "none", "cid": bound.get("cid"),
                      "teardown": None}
        # An exact bound pilot can release after our deadline observation
        # but before ownership is rechecked. Prove the closed journal/CID
        # independently, without another removal or a new readiness grant.
        if (namespace_ok and reason in ("wall_limit", "observed_rss_limit")
                and bound.get("state") == "bound"
                and action["action"] == "release_raced"):
            try:
                released = released_pilot_proof(root, worker, bound["cid"], pinned)
            except (GuardExceeded, TeardownError, OSError, ValueError):
                released = False
            if released:
                reason = "lease_released_during_limit_teardown"
                append_evidence(root, _evidence(
                    root, worker, reason=reason, result="released", bound=bound,
                    observations={"fresh_exact_cid_absence": True},
                    action=action, rss_limit=rss_limit))
                return {"schema": SCHEMA, "result": "released", "reason": reason,
                        "worker": str(worker), "cid": bound["cid"],
                        "lease_state": "released", "enforcement": "userspace_observed",
                        "kernel_enforcement": False}
        # A COPY helper group can finish and its controller release the lease
        # between our bound_group read and the ownership recheck: identity is
        # lost because the group is gone, and the harmless-exit re-read sees
        # the release. Accept only the same exact released-copy proof as the
        # before-observation branch; any other shape still fails closed.
        if (namespace_ok and reason == "identity_lost"
                and bound.get("state") == "bound_group"
                and action["action"] == "release_raced"):
            try:
                released = released_copy_proof(root, worker, pinned, graphroot, take)
            except (GuardExceeded, OSError, ValueError):
                released = False
            if released:
                event = _evidence(root, worker, reason="copy_lease_released_during_observation",
                                  result="released", bound=bound,
                                  observations={**observations,
                                                "fresh_exact_group_absence": True,
                                                "fresh_empty_store_baseline": True},
                                  action=action, rss_limit=rss_limit)
                append_evidence(root, event)
                return event
        if action["action"] == "teardown_failed":
            # Append-only follow-up: the decision above already blocks a
            # success claim, this records why no proof was produced.
            append_evidence(root, _evidence(
                root, worker, reason=reason, result=result, bound=bound,
                observations=observations, action=action,
                rss_limit=rss_limit))
        elif action["action"] == "teardown" and bound.get("state") == "bound_group":
            # A group teardown has no client receipt to carry its proof, so the
            # independent journal records the actual group + orphan evidence.
            append_evidence(root, _evidence(
                root, worker, reason=reason, result=result, bound=bound,
                observations=observations, action=action,
                rss_limit=rss_limit))
        if decision_event is None:
            persist(action)
        isolated = contained_limit(reason, bound, action, namespace_ok)
        if isolated:
            # The pre-teardown decision is already durable. Record the actual
            # fresh absence proof too, so peer isolation is independently
            # auditable. This is still a failed arm, never a successful run.
            append_evidence(root, _evidence(
                root, worker, reason=reason, result=result, bound=bound,
                observations={**observations, "contained_limit": True},
                action=action, rss_limit=rss_limit))
        # Keep previously established readiness for an exact contained limit,
        # but never advertise a fresh ALIVE record from a failed observation.
        # Unknown faults, missing proofs and failed teardown withdraw globally.
        if reason not in READINESS_PRESERVING_REASONS and not isolated:
            heartbeat.withdraw(root, target=heartbeat.alive_path(root), wall=wall,
                               reason=reason)
        failure.identity_observation = observations.get("bound", {}).get("identity")
        failure.teardown = action.get("teardown")
        failure.evidence = decision_event
        failure.watchdog_result = {
            "schema": SCHEMA, "result": result, "reason": reason,
            "worker": str(worker), "cid": bound.get("cid"),
            "process_group": bound.get("pgid"),
            "action": action["action"], "teardown": action.get("teardown"),
            "contained_limit": isolated,
            "evidence": str(evidence_path(root)),
            "enforcement": "userspace_observed", "kernel_enforcement": False}
        raise failure
    # Only a clean observation may advertise readiness. A stale or failed
    # watchdog that observes its own failure must never unblock admission.
    heartbeat.advertise(root, storage_conf=storage_conf, graphroot=graphroot,
                        env=env, wall=wall, namespace_cache=namespace_cache)
    return {"schema": SCHEMA, "result": result, "reason": reason,
            "worker": str(worker), "cid": bound.get("cid"),
            "lease_state": bound["state"], "enforcement": "userspace_observed",
            "kernel_enforcement": False}


def watch(root, worker, **kwargs):
    """Bounded single-lease loop, primarily for deterministic crash replay."""
    nap = kwargs.pop("sleep", None) or time.sleep
    interval = kwargs.pop("interval", DEFAULT_INTERVAL)
    while True:
        check_once(root, worker, **kwargs)
        nap(interval)


def _reconcile_stale_pilots(root, stale, *, storage_conf, graphroot, env):
    """Close only observed-stale exact pilot leases whose resources are absent.

    The worker lock excludes a controller in startup, execution or teardown.
    Recheck the journal under that lock, then reuse the store-verified absence
    reconciliation. Never recover an unbound lease or a process-group build.
    """
    if not stale:
        return
    path = Path(root) / ".global-worker.lock"
    try:
        fd = os.open(path, os.O_RDWR | os.O_NOFOLLOW)
        with os.fdopen(fd, "r+") as lock:
            info = os.fstat(lock.fileno())
            if not stat.S_ISREG(info.st_mode):
                return
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            current = path.stat(follow_symlinks=False)
            if (info.st_dev, info.st_ino) != (current.st_dev, current.st_ino):
                return
            active = {key: event for key, event in lease.latest(lease.events(root)).items()
                      if event.get("state") not in lease.CLOSED}
            if set(active) != set(stale):
                return
            for key, event in active.items():
                cid = event.get("cid")
                if (event.get("state") != "active" or event.get("mode") != "pilot"
                        or not isinstance(cid, str) or not binding.CID.fullmatch(cid)
                        or cid != stale[key]):
                    return
            pinned = pin_env(env, storage_conf=storage_conf)
            verify_namespace(pinned, graphroot)
            lease.reconcile(root, pinned)
    except (OSError, ValueError, TypeError, GuardExceeded):
        # No fresh proof means no recovery. Readiness stays withdrawn and the
        # next watchdog tick repeats the ordinary fail-closed observation.
        return


def supervise(root, *, storage_conf, graphroot, env=None, stop_path=None,
              ticks=None, sleep=None, interval=DEFAULT_INTERVAL, **kwargs):
    """Permanent service loop: discover and observe every active lease.

    STOP requests a boundary between arms. It never disables monitoring of a
    live arm; when no active lease remains, the watchdog keeps idling and
    advertising readiness so restart churn cannot make readiness stale.
    """
    nap = sleep if sleep is not None else time.sleep
    wall = kwargs.get("wall_clock") or time.time
    count = 0
    workers = []
    namespace_cache = kwargs.pop("namespace_cache", {})
    while ticks is None or count < ticks:
        workers = discover_workers(root)
        failed = False
        stale = {}
        for worker in workers:
            try:
                check_once(root, worker, storage_conf=storage_conf,
                           graphroot=graphroot, env=env,
                           namespace_cache=namespace_cache, **kwargs)
            except GuardExceeded as exc:
                failed = True
                if exc.reason in ("heartbeat_stale", "heartbeat_missing"):
                    cid = (getattr(exc, "watchdog_result", None) or {}).get("cid")
                    if (isinstance(cid, str) and binding.CID.fullmatch(cid)
                            and teardown.valid_proof(exc.teardown, cid)
                            and exc.teardown.get("method") == "exact_cid_inspect"):
                        stale[worker] = cid
        if stale:
            _reconcile_stale_pilots(root, stale, storage_conf=storage_conf,
                                    graphroot=graphroot, env=env)
        if not workers and not failed:
            # Idle watchdogs keep advertising readiness so restart churn
            # cannot make the record stale. An observer that just failed
            # closed never re-advertises until a clean observation does.
            heartbeat.advertise(root, storage_conf=storage_conf,
                                graphroot=graphroot, env=env, wall=wall,
                                namespace_cache=namespace_cache)
        count += 1
        # Boundary requested: no new admissions should happen, but the service
        # stays alive to preserve readiness and observe any unexpected lease.
        if stop_path and Path(stop_path).exists() and not discover_workers(root):
            workers = []
        nap(interval)
    boundary = bool(stop_path and Path(stop_path).exists()
                   and not discover_workers(root))
    return {"result": "boundary" if boundary else "observing",
            "ticks": count, "workers": workers}


# Re-exported so admission and the CLI use one availability contract.
ping = heartbeat.ping
read_alive = heartbeat.read_alive
alive_path = heartbeat.alive_path
