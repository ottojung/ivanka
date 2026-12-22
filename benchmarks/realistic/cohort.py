"""The realistic cohort v1 (Intent 027, milestone 3): every design at every depth.

    python -m benchmarks.realistic.cohort OUT_DIR [--jobs N]

Eleven designs (HIV near-full-length, the HIV V3 amplicon, the HCV NS5b
amplicon for genotypes 1a, 1b, 2a, 2b, 3a, 4a, 5a and 6a, and diploid
HLA-B) at depths 5, 13, 30, 100 and 300, with 2x251 and 2x301 reads, as one
clonal sample (seed 0) and one three-haplotype quasispecies at 1% diversity
(seed 1), plus a heavily contaminated sample per design and read length.

Real MiSeq runs reach far deeper than 300x (the 198 physical samples hold a
median of 22,000 to 45,000 read pairs, thousands-fold coverage), and frozen
MiCall makes no consensus for most cases at 300x or less. So the same clonal
and quasispecies samples also come at 1000x and 3000x with 2x251 reads, the
read length of every physical sample, for the comparison inside MiCall.
Frozen MiCall's merge-mates step panics on 301-cycle reads, so the 2x301
cases are for the assembler's own output only.
"""
import argparse
import json
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from .generate import Spec, generate

DESIGNS = ("hiv_nfl", "hiv_v3", "hcv_1a", "hcv_1b", "hcv_2a", "hcv_2b", "hcv_3a",
           "hcv_4a", "hcv_5a", "hcv_6a", "hla_b")
DEPTHS = (5, 13, 30, 100, 300)
MICALL_DEPTHS = (1000, 3000)
READ_LENGTHS = (251, 301)
HEAVY = {"phix": 0.05, "human_mito": 0.03, "cross_sample": 0.02, "adapter_dimer": 0.01}


def specs():
    out = []
    for design in DESIGNS:
        for read_length in READ_LENGTHS:
            for depth in DEPTHS:
                out.append(Spec(design, depth, read_length, haplotypes=1, within=0.0, seed=0))
                out.append(Spec(design, depth, read_length, haplotypes=3, within=0.01, seed=1))
            out.append(Spec(design, 100, read_length, contamination=HEAVY, seed=2))
        for depth in MICALL_DEPTHS:
            out.append(Spec(design, depth, 251, haplotypes=1, within=0.0, seed=0))
            out.append(Spec(design, depth, 251, haplotypes=3, within=0.01, seed=1))
    return out


def _one(args):
    root, spec = args
    case = generate(root, spec)
    record = json.loads((case / "hidden-truth" / "manifest.json").read_text())
    return {"id": case.name, "spec": record["spec"], "sha256": record["sha256"]}


def build(root, jobs=None):
    root = Path(root)
    root.mkdir(parents=True)
    with ProcessPoolExecutor(jobs or os.cpu_count() or 1) as pool:
        cases = list(pool.map(_one, [(root, s) for s in specs()]))
    manifest = {"schema": "ivanka.realistic.cohort.v1", "samples": len(cases),
                "cases": sorted(cases, key=lambda c: c["id"])}
    (root / "cohort.json").write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("out", type=Path)
    parser.add_argument("--jobs", type=int)
    args = parser.parse_args()
    print(json.dumps({"samples": build(args.out, args.jobs)["samples"]}))


if __name__ == "__main__":
    main()
