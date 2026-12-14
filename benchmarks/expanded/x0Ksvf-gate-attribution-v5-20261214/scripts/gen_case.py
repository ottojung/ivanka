#!/usr/bin/env python3
"""Generate one declared v5 case in its own process (memory-safe)."""
import sys
from pathlib import Path

REPO = Path("/workspace/LLXPfRzJ-x0Ksvf-jackpot-v5-20261214/ivanka")
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "benchmarks"))

from benchmarks.expanded.synthetic import (  # noqa: E402
    PCR_JACKPOT_UMI_MODE, generate_case)

kind = sys.argv[1]
seed = int(sys.argv[2])
root = Path(sys.argv[3])
if kind == "dense":
    case = root / f"pcr_jackpot-jackpot-m520-s{seed:03d}"
    args = ("jackpot", 20000, 520)
elif kind == "independent":
    case = root / f"pcr_jackpot-independent-m520-s{seed:03d}"
    args = ("independent", 520, 520)
elif kind == "clonal":
    case = root / f"pcr_jackpot-clonal-m520-s{seed:03d}"
    args = ("clonal", 20000, 520)
elif kind == "noumi":
    case = root / f"pcr_jackpot-s{seed:03d}"
    args = None
else:
    raise SystemExit(f"unknown kind {kind}")
if (case / "manifest.json").is_file():
    print(f"exists {case}")
else:
    if case.is_dir():
        import shutil
        shutil.rmtree(case)
    if args is None:
        generate_case(root, "pcr_jackpot", seed, 2000)
    else:
        pool, pairs, molecules = args
        generate_case(root, "pcr_jackpot", seed, pairs,
                      umi_mode=PCR_JACKPOT_UMI_MODE, umi_pool=pool,
                      umi_molecules=molecules)
    print(f"generated {case}")
