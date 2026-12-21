#!/usr/bin/env python3
"""Provision a reviewed benchmark budget without disturbing an active arm.

Read the effective delegated host limits, not host-wide free memory/disk.
There is deliberately no free-space admission predicate. An operator must
explicitly select the overhead and foreground reservation; a running pool
can never be silently resized by this tool.

The kernel-enforced per-container cap stays the fixed 4 GB policy. An
optional measured working-set evidence file may lower only the *admission*
charge, so more arms fit in the same pool while every arm keeps the same
hard limit. The evidence is a lower bound on real peaks (sampled RSS), so
the charge is never below 1.5 times its recorded maximum.
"""
import argparse
import json
from dataclasses import asdict
from fractions import Fraction
import os
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]),
               str(Path(__file__).resolve().parents[1] / "benchmarks")]
from assembler_bench.exploratory_runtime.pilot import RAM_LIMIT  # noqa: E402
from fail_closed_guard import resource_pool  # noqa: E402
from fail_closed_guard.resource_budget import Budget, GIB  # noqa: E402

MIB = 1024**2
EVIDENCE_SCHEMA = "ivanka.benchmark.measured-working-set.v1"
MIN_MARGIN = 1.5


def measured_admission(path, *, margin):
    """Derive an admission charge from recorded whole-tree RSS evidence.

    The recorded maximum is a sampled lower bound, so the margin is a
    mandatory safety factor, not an optimisation knob to shave to one.
    """
    if not isinstance(margin, (int, float)) or margin < MIN_MARGIN:
        raise ValueError("measured admission margin must be at least %.1f"
                         % MIN_MARGIN)
    row = json.loads(Path(path).read_bytes())
    if (not isinstance(row, dict) or row.get("schema") != EVIDENCE_SCHEMA
            or not isinstance(row.get("source"), str) or not row["source"]):
        raise ValueError("invalid measured working-set evidence")
    observed = row.get("max_sampled_process_tree_rss_bytes")
    if type(observed) is not int or observed <= 0:
        raise ValueError("invalid measured working-set evidence")
    exact = Fraction(observed) * Fraction(str(margin))
    charge = -(-exact.numerator // exact.denominator)
    charge = -(-charge // MIB) * MIB
    if charge >= RAM_LIMIT:
        raise ValueError("measured admission does not improve the fixed cap")
    return charge, observed


def checked_budget(*, cgroup, affinity, logical_cpus, overhead_gib, core_slots,
                   threads, admission_bytes=None):
    group = Path(cgroup)
    try:
        limit = (group / "memory.max").read_text().strip()
        quota, period = (group / "cpu.max").read_text().split()
    except FileNotFoundError:
        raise ValueError(
            "delegated cgroup v2 limits not found under %s" % group) from None
    if limit == "max":
        raise ValueError("explicit finite delegated memory ceiling required")
    capacity = len(affinity)
    if quota != "max":
        capacity = min(capacity, int(quota) // int(period))
    if logical_cpus > capacity:
        raise ValueError("requested logical CPUs exceed delegated host capacity")
    budget = Budget(logical_cpus, int(limit), overhead_gib * GIB,
                    core_slots, threads, RAM_LIMIT,
                    admission_memory_bytes=admission_bytes)
    if budget.background_slots < 1:
        raise ValueError("no room for any background arm")
    return budget


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", required=True, type=Path)
    p.add_argument("--cgroup", type=Path, default=Path("/sys/fs/cgroup"))
    p.add_argument("--logical-cpus", required=True, type=int)
    p.add_argument("--overhead-gib", required=True, type=int)
    p.add_argument("--core-slots", required=True, type=int)
    p.add_argument("--threads", required=True, type=int)
    p.add_argument("--admission-evidence", type=Path)
    p.add_argument("--admission-margin", type=float, default=MIN_MARGIN)
    p.add_argument("--apply", action="store_true")
    a = p.parse_args(argv)
    admission = observed = None
    if a.admission_evidence is not None:
        admission, observed = measured_admission(
            a.admission_evidence, margin=a.admission_margin)
    b = checked_budget(cgroup=a.cgroup, affinity=os.sched_getaffinity(0),
                       logical_cpus=a.logical_cpus, overhead_gib=a.overhead_gib,
                       core_slots=a.core_slots, threads=a.threads,
                       admission_bytes=admission)
    if a.apply:
        resource_pool.initialize(a.root, b)
    print(json.dumps({"budget": asdict(b), "background_slots": b.background_slots,
                      "core_slots": b.core_slots,
                      "hard_cap_bytes": RAM_LIMIT,
                      "measured_max_rss_bytes": observed,
                      "admission_margin": (a.admission_margin
                                           if admission is not None else None),
                      "applied": a.apply}, sort_keys=True))


if __name__ == "__main__":
    main()
