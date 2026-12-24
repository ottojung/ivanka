#!/usr/bin/env python3
"""Close the lease of a guarded COPY build that ended without releasing it.

    PYTHONPATH=.:benchmarks python3 scripts/copy_overlay_recover.py --lease copy-<plan16>

Runs fail_closed_guard.copy_overlay.recover on the shared PX root, then retires
the build's terminal STOP when its reservation allows it.  It closes nothing
that is still alive or ambiguous.
"""
import argparse
import json
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(BASE), str(BASE / "benchmarks")]
from benchmarks.fail_closed_guard import copy_recover, terminal  # noqa: E402
from benchmarks.expanded import p1_bounded_pilot_runner as r  # noqa: E402


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--lease", required=True)
    p.add_argument("--root", type=Path, default=Path(r.SHARED_PX_BOUNDARY["worker_root"]))
    a = p.parse_args()
    if not a.lease.startswith("copy-"):
        raise SystemExit("only copy_overlay leases")
    proof = copy_recover.recover(a.root, a.lease,
                                 storage_conf=r.SHARED_PX_BOUNDARY["storage_conf"],
                                 graphroot=r.SHARED_PX_BOUNDARY["graphroot"])
    print(json.dumps({"released": a.lease, "proof": proof}, sort_keys=True))
    print(json.dumps({"stop": terminal.consume_all(a.root)}, sort_keys=True, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
