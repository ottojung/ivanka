"""Admit only complete, nonmultiplexed hardware measurements."""
from .events import EVENTS


def totals(rows, errors, cpus, final):
    result = {}
    for event in EVENTS:
        selected = [row for row in rows if row["event"] == event]
        valid = (bool(cpus) and cpus == final and len(selected) == len(cpus)
                 and {r["cpu"] for r in selected} == cpus
                 and not any(e["event"] == event for e in errors)
                 and any(r["enabled_ns"] > 0 for r in selected)
                 and all(r["enabled_ns"] == r["running_ns"] for r in selected))
        result[event] = sum(r["count"] for r in selected) if valid else None
    user, kernel = result["instructions_user"], result["instructions_kernel"]
    result["instructions_total"] = user + kernel if None not in (user, kernel) else None
    return result
