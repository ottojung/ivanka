"""Bounded synthetic-only calibration of reference-independent read metrics.

Known truth is used to construct controls, never passed as evaluation metadata.
No sequences, paths, read names, or individual placements are printed.
"""
import argparse
from dataclasses import replace
import json
from pathlib import Path
import random
import time

from benchmarks.read_metrics_oracle import (
    Config, bounded_fasta, evaluate, original_pair_sample, rc,
)


def controls(truth):
    rng = random.Random(271828)
    substituted = []
    for seq in truth:
        chars = list(seq)
        for pos in rng.sample(range(len(seq)), max(1, len(seq)//100)):
            chars[pos] = rng.choice(sorted(set("ACGT")-{chars[pos]}))
        substituted.append("".join(chars))
    return {
        "truth": truth,
        "duplicate": truth + [rc(seq) for seq in truth],
        "fragmented": [part for seq in truth
                       for part in (seq[:len(seq)//2+100], seq[len(seq)//2-100:])],
        "deletion_10pct": [seq[:len(seq)*45//100]+seq[len(seq)*55//100:]
                           for seq in truth],
        "substitution_1pct": substituted,
        "rotated": [seq[len(seq)//2:]+seq[:len(seq)//2] for seq in truth],
        **({"one_variant":truth[:1]} if len(truth)>1 else {}),
    }


def calibrate(case, cfg):
    reads, total = original_pair_sample(case/"reads/R1.fastq.gz",
                                        case/"reads/R2.fastq.gz",cfg.max_pairs)
    truth = list(bounded_fasta(case/"hidden-truth/haplotypes.fasta",cfg.max_assembly_bases))
    rows = {}
    for name, seqs in controls(truth).items():
        start = time.monotonic()
        report = evaluate(seqs,reads,cfg)
        rows[name] = {"values":report["values"],"counts":report["counts"],
                      "seeded_likelihood_status":report["seeded_likelihood_status"],
                      "seconds":round(time.monotonic()-start,3)}
    return {"case":case.name,"original_pairs":total,"results":rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case",type=Path,nargs="+")
    parser.add_argument("--max-pairs",type=int,default=1000)
    args = parser.parse_args()
    cfg = replace(Config(), max_pairs=args.max_pairs,
                  likelihood_base_budget=0, seeded_candidate_budget=2000000)
    for case in args.case:
        print(json.dumps(calibrate(case,cfg),sort_keys=True,allow_nan=False),flush=True)


if __name__ == "__main__":
    main()
