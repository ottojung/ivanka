"""Additional kernel measurements; separate from legacy RSS and elapsed time."""
METRICS = {
    "instructions_user": ("Retired userspace instructions", "instructions"),
    "instructions_kernel": ("Retired kernel-mode instructions", "instructions"),
    "instructions_total": ("Retired CPU instructions (total)", "instructions"),
    "cycles": ("CPU cycles", "cycles"),
    "cache_misses": ("CPU cache misses", "events"),
    "branch_misses": ("CPU branch mispredictions", "events"),
    "peak_memory_mib": ("Kernel-accounted peak memory", "MiB"),
    "peak_swap_mib": ("Kernel-accounted peak swap", "MiB"),
    "peak_tasks": ("Peak kernel-accounted tasks", "tasks"),
    "cpu_seconds": ("Total CPU time", "seconds"),
    "user_cpu_seconds": ("Userspace CPU time", "seconds"),
    "system_cpu_seconds": ("Kernel CPU time", "seconds"),
    "pgfault": ("Page faults", "events"),
    "pgmajfault": ("Major page faults", "events"),
    "oom": ("Cgroup out-of-memory events", "events"),
    "oom_kill": ("Cgroup OOM kills", "events"),
    "io_top_rbytes": ("Topmost accounted device read bytes", "bytes"),
    "io_top_wbytes": ("Topmost accounted device write bytes", "bytes"),
    "io_top_rios": ("Topmost accounted device read requests", "requests"),
    "io_top_wios": ("Topmost accounted device write requests", "requests"),
}
for resource in ("cpu", "memory", "io"):
    for mode in ("some", "full"):
        METRICS[f"{resource}_pressure_{mode}_seconds"] = (
            f"{resource.upper()} pressure ({mode})", "seconds")


def catalog():
    return {"kernel_" + key: value for key, value in METRICS.items()}


def explanations():
    result = {}
    for key, (label, unit) in METRICS.items():
        detail = ("Raw hardware count, only when every eligible CPU counter has "
                  "complete nonmultiplexed coverage." if key.startswith("instructions")
                  or key in ("cycles", "cache_misses", "branch_misses")
                  else "Kernel cgroup v2 counter for the container and descendants.")
        if key == "peak_memory_mib":
            detail += " High-water mark includes charged file cache and kernel memory, not RSS."
        if key.startswith("io_top_"):
            detail += " Topmost recorded devices only, excluding underlying recorded layers; not physical disk traffic."
        if "pressure_" in key:
            detail += " Cumulative stall time, affected by contention."
        result["kernel_" + key] = (
            f"{label}. {detail}", f"Per container attempt; {unit}.",
            "Linux cgroup/PMU accounting", "lower")
    return result
