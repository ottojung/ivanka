#!/usr/bin/env python3
"""Provision a reviewed benchmark budget without disturbing an active arm.

Read the effective delegated host limits, not host-wide free memory/disk.
There is deliberately no free-space admission predicate. An operator must
explicitly select the overhead and foreground reservation; a running pool
can never be silently resized by this tool.
"""
import argparse
import json
import os
import sys
from dataclasses import asdict
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]),
               str(Path(__file__).resolve().parents[1] / "benchmarks")]
from assembler_bench.exploratory_runtime.pilot import RAM_LIMIT  # noqa: E402
from fail_closed_guard import resource_pool  # noqa: E402
from fail_closed_guard.resource_budget import Budget, GIB  # noqa: E402


def checked_budget(*, cgroup, affinity, logical_cpus, overhead_gib, core_slots, threads):
    group = Path(cgroup)
    limit = (group / "memory.max").read_text().strip()
    if limit == "max":
        raise ValueError("explicit finite delegated memory ceiling required")
    quota, period = (group / "cpu.max").read_text().split()
    capacity = len(affinity)
    if quota != "max":
        capacity = min(capacity, int(quota) // int(period))
    if logical_cpus > capacity:
        raise ValueError("requested logical CPUs exceed delegated host capacity")
    budget = Budget(logical_cpus, int(limit), overhead_gib * GIB,
                    core_slots, threads, RAM_LIMIT)
    if budget.background_slots < 1:
        raise ValueError("no room for any background arm")
    return budget


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", required=True, type=Path)
    p.add_argument("--logical-cpus", required=True, type=int)
    p.add_argument("--overhead-gib", required=True, type=int)
    p.add_argument("--core-slots", required=True, type=int)
    p.add_argument("--threads", required=True, type=int)
    p.add_argument("--apply", action="store_true")
    a = p.parse_args(argv)
    b = checked_budget(cgroup="/sys/fs/cgroup", affinity=os.sched_getaffinity(0),
                       logical_cpus=a.logical_cpus, overhead_gib=a.overhead_gib,
                       core_slots=a.core_slots, threads=a.threads)
    if a.apply:
        resource_pool.initialize(a.root, b)
    print(json.dumps({"budget": asdict(b), "background_slots": b.background_slots,
                      "core_slots": b.core_slots, "applied": a.apply}, sort_keys=True))


if __name__ == "__main__":
    main()
