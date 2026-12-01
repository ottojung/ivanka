"""Export only prospective, completed measurements; historical missing stays missing."""
from .usage import number, pairs, pressure
from .summary import totals


def values(record):
    if (not isinstance(record, dict)
            or record.get("schema") != "ivanka.kernel-accounting.v1"
            or record.get("scope") != "podman_container_descendants"
            or record.get("status") != "complete"):
        return {}
    stats = record.get("cgroup") or {}
    cpu, mem, events = (pairs(stats.get(key)) for key in
                        ("cpu.stat", "memory.stat", "memory.events"))
    if ("populated 0" not in (stats.get("cgroup.events") or "").splitlines()
            or not cpu.get("usage_usec") or not number(stats.get("memory.peak"))):
        return {}
    result = {}
    def add(key, val, divisor=1):
        if type(val) is int and val >= 0:
            result["kernel_" + key] = val if divisor == 1 else val / divisor
    for event, val in verified_totals(record.get("pmu")).items():
        if event in ("instructions_user", "instructions_kernel", "instructions_total",
                     "cycles", "cache_misses", "branch_misses"):
            add(event, val)
    for key, field in (("peak_memory_mib", "memory.peak"),
                       ("peak_swap_mib", "memory.swap.peak")):
        add(key, number(stats.get(field)), 1048576)
    add("peak_tasks", number(stats.get("pids.peak")))
    for key, field in (("cpu_seconds", "usage_usec"), ("user_cpu_seconds", "user_usec"),
                       ("system_cpu_seconds", "system_usec")):
        add(key, cpu.get(field), 1000000)
    for field in ("pgfault", "pgmajfault"):
        add(field, mem.get(field))
    for field in ("oom", "oom_kill"):
        add(field, events.get(field))
    for resource in ("cpu", "memory", "io"):
        for mode in ("some", "full"):
            add(resource + "_pressure_" + mode + "_seconds",
                pressure(stats.get(resource + ".pressure"), mode), 1000000)
    for field in ("rbytes", "wbytes", "rios", "wios"):
        add("io_top_" + field, (record.get("io_top") or {}).get(field))
    return result

def verified_totals(pmu):
    """Re-derive counters from raw observations; never trust a claimed total."""
    if not isinstance(pmu, dict):
        return {}
    try:
        rows = pmu["raw"]
        cpus, final = set(pmu["cpus"]), set(pmu["final_cpus"])
        if any(type(c) is not int or c < 0 for c in cpus | final):
            return {}
        if any(type(r[k]) is not int or r[k] < 0 for r in rows
               for k in ("cpu", "count", "enabled_ns", "running_ns")):
            return {}
        result = totals(rows, pmu["errors"], cpus, final)
        return result if result == pmu["totals"] else {}
    except (KeyError, TypeError, ValueError):
        return {}
