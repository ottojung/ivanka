"""Finalize measurements only after the dedicated cgroup is empty."""
import os
from pathlib import Path

from . import counters, usage


def result(attempt):
    from .attempt import SCHEMA
    record = {"schema": SCHEMA, "scope": "podman_container_descendants",
              "kernel": os.uname().release, "status": "unavailable"}
    if attempt.error or attempt.group is None:
        record["reason"] = attempt.error or "not_started"
        return record
    try:
        record["cpu_model"] = next(
            line.split(":", 1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
            if line.startswith("model name"))
    except (OSError, StopIteration):
        record["cpu_model"] = None
    if attempt.profile_attestation is not None:
        record["resource_profile"] = attempt.profile_attestation
    stats = usage.snapshot(attempt.group)
    record["cgroup"] = stats
    from .block_io import summary
    record["io_top"] = summary(stats["io.stat"])
    if attempt.pmu_error:
        record["pmu_error"] = attempt.pmu_error
    else:
        try:
            record["pmu"] = counters.finish(attempt.entries, attempt.errors,
                                            attempt.group, attempt.cpus)
        except (OSError, ValueError, RuntimeError) as exc:
            record["pmu_error"] = type(exc).__name__
    cpu = usage.pairs(stats["cpu.stat"]).get("usage_usec")
    peak = usage.number(stats["memory.peak"])
    if (stats["cgroup.events"] or "").splitlines().count("populated 0") != 1:
        record.update(status="incomplete", reason="cgroup_not_empty")
    elif cpu and peak:
        record["status"] = "complete"
    else:
        record["reason"] = "no_workload_or_kernel_accounting"
    return record
