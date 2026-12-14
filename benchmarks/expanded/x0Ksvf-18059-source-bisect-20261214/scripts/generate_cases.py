#!/usr/bin/env python3
"""Generate the fixed dense-jackpot cases for the 18059 source bisection.

Uses the benchmark generator from source 360fa1e0 only. The generated case is
a fixed input reused by every assembler arm; truth is never passed to a binary.
"""
import hashlib
import json
import sys
from pathlib import Path

REPO = Path("/workspace/3pk6FRXtH91v8xmwgAfXDq-gasped-x0Ksvf-source-bisect-20261214/arms/360fa1e0")
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "benchmarks"))

from benchmarks.expanded.synthetic import (  # noqa: E402
    PCR_JACKPOT_UMI_MODE, generate_case)


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    data_root = Path(sys.argv[1])
    seeds = (18059, 1083)
    checks = {}
    for seed in seeds:
        name = f"pcr_jackpot-jackpot-m520-s{seed:03d}"
        case = data_root / name
        if not (case / "manifest.json").is_file():
            generate_case(data_root, "pcr_jackpot", seed, 20000,
                          umi_mode=PCR_JACKPOT_UMI_MODE, umi_pool="jackpot",
                          umi_molecules=520)
        manifest = json.loads((case / "manifest.json").read_text())
        checks[str(seed)] = {
            rel: {"sha256": digest,
                  "manifest": manifest["sha256"].get(rel),
                  "match": manifest["sha256"].get(rel) == digest}
            for rel, digest in PINNED[seed].items()}
    print(json.dumps(checks, indent=2, sort_keys=True))
    return 0 if all(c["match"] for row in checks.values() for c in row.values()) else 1


PINNED = {
    18059: {
        "reads/R1.fastq.gz": "29fe15c0503aaa89eeeea4d1fc9e3f201a4510ba3f24d2951b87279a5e7876a0",
        "reads/R2.fastq.gz": "6eafe7b5a6472a18d27b5749c10da7614a2894bfd3fffa491d38f14a8ae9c855",
        "hidden-truth/haplotypes.fasta": "dad339daeac6b9240af9328d566080ab46b5012fbb1a5af6cadb04da2f999bda",
        "hidden-truth/molecule-labels.json": "ac8fd68e9e52b270bb09a1b3278d34c6a1c027675157df4145b9938b0b53fe39",
    },
    1083: {
        "reads/R1.fastq.gz": "b0e3fc36b9f21fb49610c0ba9059b57a15139666a3f30545eca6124f4b236a9c",
        "reads/R2.fastq.gz": "8b4359b5d99506edd71f9bd80155e657c55111142b5a39441bc2b850868e5c1a",
        "hidden-truth/haplotypes.fasta": "bc1ad8bcb4312bf6dcf4173295ad59bff7ef73fef57e9436ff568d203315447d",
    },
}

if __name__ == "__main__":
    sys.exit(main())
