"""Held-out synthetic control evaluation for the cross-fitted likelihood."""
import argparse
import json
from dataclasses import replace
from pathlib import Path

from benchmarks.read_metrics_calibration import controls
from benchmarks.read_metrics_insert_crossfit import evaluate
from benchmarks.read_metrics_oracle import Config, bounded_fasta, original_pair_sample


def calibrate(case, cfg):
    pairs, total = original_pair_sample(case/"reads/R1.fastq.gz",
                                        case/"reads/R2.fastq.gz",cfg.max_pairs)
    truth = list(bounded_fasta(case/"hidden-truth/haplotypes.fasta",
                               cfg.max_assembly_bases))
    return {"case": case.name, "original_pairs": total,
            "results": {name: evaluate(seqs, pairs, cfg)
                        for name, seqs in controls(truth).items()}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", nargs="+", type=Path)
    parser.add_argument("--max-pairs", type=int, default=500)
    args = parser.parse_args()
    cfg = replace(Config(), max_pairs=args.max_pairs, seeded_candidate_budget=2000000)
    for case in args.case:
        print(json.dumps(calibrate(case,cfg),sort_keys=True,allow_nan=False),flush=True)


if __name__ == "__main__":
    main()
