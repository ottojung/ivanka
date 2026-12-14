#!/usr/bin/env python3
"""Generate one declared dense-jackpot case in its own process (memory-safe)."""
import sys
from pathlib import Path

REPO = Path("/workspace/jHSOjYa3-x0Ksvf-jackpot-20261214/ivanka")
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "benchmarks"))

from benchmarks.expanded.synthetic import (  # noqa: E402
    PCR_JACKPOT_UMI_MODE, generate_case)

seed = int(sys.argv[1])
root = Path(sys.argv[2])
case = root / f"pcr_jackpot-jackpot-m520-s{seed:03d}"
if (case / "manifest.json").is_file():
    print(f"exists {case}")
else:
    if case.is_dir():
        import shutil
        shutil.rmtree(case)
    generate_case(root, "pcr_jackpot", seed, 20000,
                  umi_mode=PCR_JACKPOT_UMI_MODE, umi_pool="jackpot",
                  umi_molecules=520)
    print(f"generated {case}")
