#!/usr/bin/env python3
"""Pinned coherent-candidate entrypoint; all execution stays in the guard."""
from pathlib import Path
import sys

BASE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(BASE), str(BASE / "benchmarks")]
sys.dont_write_bytecode = True
from benchmarks.expanded import p1_bounded_pilot_runner as runner  # noqa: E402


if __name__ == "__main__":
    raise SystemExit(runner.main(sys.argv[1:]))
