#!/usr/bin/env python3
"""Durable comparator-only P1 calibration entrypoint.

Use the exact signed repository checkout and the shared parallel campaign
launcher. The bounded runner validates the final parsed request, complete
canonical cohort, calibration input pins, frozen rival image, watchdog and
operator slot. This entrypoint creates no grants and never bypasses the guard.
"""
from pathlib import Path
import sys

BASE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(BASE), str(BASE / "benchmarks")]
sys.dont_write_bytecode = True
from benchmarks.expanded import p1_bounded_pilot_runner as runner  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(runner.main(["--canonical-calibration-roster", *sys.argv[1:]]))
