"""Intent 025's harness fault for a SIGKILLed run (stdlib only; shared by the
publisher and the campaign runner so the rule cannot drift between them)."""
import datetime

# Recorded errors that show the assembler itself ended the run under the fixed
# contract (as benchmarks/expanded/p1_sanctioned_retry.ASSEMBLER_FAILURES).
ASSEMBLER_FAILURES = frozenset({"observed_rss_limit", "wall_limit", "oom_killed",
                                "memory_limit", "cgroup_oom"})
SIGKILL_EXITS = (137, -9)


# A kill is put down to the host only well inside both contract limits: the
# independent watchdog also enforces 4 GB and the wall limit by tearing the
# container down, which the arm records as a plain SIGKILL exit (it attaches no
# reason), so a run near either limit may have been the watchdog's kill.
WALL_MARGIN_SECONDS = 120


def external_kill(arm, guard):
    """Killed by SIGKILL while the run's own complete kernel accounting shows no
    out-of-memory kill, with peak memory under half its limit and the death well
    before its deadline: the records do not show the assembler caused it, so
    intent 025 classes it as a harness fault (as p1_sanctioned_retry does)."""
    if (arm.get("status") != "failed" or arm.get("exit_code") not in SIGKILL_EXITS
            or arm.get("error") in ASSEMBLER_FAILURES or arm.get("score") is not None):
        return False
    accounting = arm.get("kernel_accounting") or {}
    events = (accounting.get("cgroup") or {}).get("memory.events")
    if accounting.get("status") != "complete" or not isinstance(events, str):
        return False
    counts = dict(line.split() for line in events.splitlines() if len(line.split()) == 2)
    if counts.get("oom_kill") != "0" or counts.get("oom") != "0":
        return False
    guard = guard or {}
    limit = (accounting.get("resource_profile") or {}).get("memory_bytes")
    peaks = [arm.get("peak_sampled_rss_bytes"), guard.get("peak_rss")]
    if (type(limit) is not int or not all(type(x) is int for x in peaks)
            or max(peaks) * 2 >= limit):
        return False
    deadline = guard.get("deadline_utc")
    seen = ((arm.get("teardown") or {}).get("absence_proof") or {}).get("checked_at_utc")
    try:
        died = datetime.datetime.strptime(seen, "%Y-%m-%dT%H:%M:%SZ").replace(
            tzinfo=datetime.timezone.utc).timestamp()
    except (TypeError, ValueError):
        return False
    return isinstance(deadline, (int, float)) and died + WALL_MARGIN_SECONDS <= deadline
