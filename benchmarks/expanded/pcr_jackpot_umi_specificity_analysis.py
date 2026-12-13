"""Score the sealed v10 specificity matrix and apply the predeclared G1-G8.

The SEAL is verified before any truth file is opened. This module is pure
analysis over recorded arm digests and sealed FASTA outputs; it runs no
assembler.
"""
import argparse
import json
import sys
from pathlib import Path
from statistics import mean

from .pcr_jackpot_umi_cap import score_output
from .pcr_jackpot_umi_specificity import (
    CONTROL_CAPS, CONTROL_SEED, DENSE_CAPS, DENSE_SEEDS, DENSE_TRANSFORMS,
    NOUMI_SEED, PRIMARY_CAP, SPARSE_CAPS, SPARSE_SEEDS, SPARSE_TRANSFORMS,
    arm_output, build_cases, sha256_file)


def verify_seal(out_dir):
    lines = (Path(out_dir) / "SEAL.sha256").read_text().splitlines()
    checked = 0
    for line in lines:
        digest, relative = line.split("  ", 1)
        if sha256_file(Path(out_dir) / relative) != digest:
            raise ValueError(f"seal mismatch: {relative}")
        checked += 1
    return checked


def load_records(out_dir):
    records = {}
    for line in (Path(out_dir) / "runs.jsonl").read_text().splitlines():
        row = json.loads(line)
        records[(row["arm"], row["name"], row["seed"])] = row["record"]
    return records


def score_matrix(out_dir, cases, records):
    scores = {}
    for arm, name, seed in records:
        output = arm_output(out_dir, arm, name, seed)
        scores[(arm, name, seed)] = score_output(cases[(name, seed)], output)
    return scores


def deltas_for(scores, names, seeds, caps):
    result = {}
    for name in names:
        for seed in seeds:
            base = scores[("off", name, seed)]["score"]
            for cap in caps:
                result[(name, seed, cap)] = (
                    scores[(f"on{cap}", name, seed)]["score"] - base)
    return result


def decide(identity, pos, dense, sparse):
    """Return (go, reasons, metrics) for the predeclared G1-G8 rule."""
    reasons = []
    if not identity["valid"]:
        reasons.append("arm-invalid")
    if not (identity["i1"] and identity["i2"]):
        reasons.append("identity-mismatch")
    if not all(value >= -50 for value in pos.values()):
        reasons.append("positive-control-suppressed")
    margins = [dense[("SPLIT", seed, 16)] - dense[("EXACT", seed, 16)]
               for seed in DENSE_SEEDS]
    if not (all(margin >= 1000 for margin in margins)
            and mean(margins) >= 1000):
        reasons.append("cap-not-molecule-specific")
    if not all(dense[("SPLIT", seed, cap)] >= -50
               for seed in DENSE_SEEDS for cap in (32, 64, 128)):
        reasons.append("molecule-preservation-failed")
    top16 = mean(dense[("SPLIT-TOP", seed, 16)] for seed in DENSE_SEEDS)
    top32 = mean(dense[("SPLIT-TOP", seed, 32)] for seed in DENSE_SEEDS)
    if not (top16 <= -100 and top32 >= -50):
        reasons.append("titration-mismatch")
    if not all(dense[("EXACT", seed, cap)] >= -50
               for seed in DENSE_SEEDS for cap in (64, 128)):
        reasons.append("cap64-or-128-regression")
    if not (all(sparse[("EXACT", seed, cap)] <= -100
                for seed in SPARSE_SEEDS for cap in SPARSE_CAPS)
            and all(sparse[("SPLIT", seed, cap)] >= -50
                    for seed in SPARSE_SEEDS for cap in SPARSE_CAPS)):
        reasons.append("sparse-discrimination-failed")
    metrics = {"split_minus_exact_on16": dict(zip(DENSE_SEEDS, margins)),
               "split_top_on16_mean": top16, "split_top_on32_mean": top32}
    return not reasons, reasons, metrics


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--data-root", type=Path, required=True)
    args = parser.parse_args()
    out_dir = args.out
    sealed = verify_seal(out_dir)
    records = load_records(out_dir)
    cases, _ = build_cases(args.data_root)
    scores = score_matrix(out_dir, cases, records)
    dense = deltas_for(scores, DENSE_TRANSFORMS, DENSE_SEEDS, DENSE_CAPS)
    sparse = deltas_for(scores, SPARSE_TRANSFORMS, SPARSE_SEEDS, SPARSE_CAPS)
    pos = {cap: scores[(f"on{cap}", "POS-DENSE", CONTROL_SEED)]["score"]
           - scores[("off", "POS-DENSE", CONTROL_SEED)]["score"]
           for cap in CONTROL_CAPS}
    i1 = all(len({records[(arm, name, seed)]["sha256"]
                  for name in DENSE_TRANSFORMS for arm in ("off",)}) == 1
             for seed in DENSE_SEEDS)
    i2 = (records[("off", "NOUMI", NOUMI_SEED)]["sha256"]
          == records[(f"on{PRIMARY_CAP}", "NOUMI", NOUMI_SEED)]["sha256"])
    validity = json.loads((out_dir / "validity.json").read_text())
    identity = {"valid": validity["all_rc0_and_output_present"]
                and validity["unique"] and validity["recorded"] == 79
                and sealed == 79, "i1": i1, "i2": i2, "sealed": sealed}
    go, reasons, metrics = decide(identity, pos, dense, sparse)
    report = {
        "go": go, "reasons": reasons, "identity": identity, "pos": pos,
        "dense": {f"{name}-s{seed}-cap{cap}": value
                  for (name, seed, cap), value in dense.items()},
        "sparse": {f"{name}-s{seed}-cap{cap}": value
                   for (name, seed, cap), value in sparse.items()},
        "metrics": metrics,
        "dense_on_scores": {f"{name}-s{seed}-{arm}": scores[(arm, name, seed)]
                            ["score"]
                            for name in DENSE_TRANSFORMS for seed in DENSE_SEEDS
                            for arm in ("off", "on16", "on32", "on64", "on128")},
    }
    (out_dir / "analysis-v10.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n")
    lines = [f"GO {go}", f"reasons {reasons}", f"identity {identity}",
             f"positive control {pos}", f"metrics {metrics}"]
    for seed in DENSE_SEEDS:
        lines.append(f"dense seed {seed}: " + " ".join(
            f"{name}[16={dense[(name, seed, 16)]:.2f},"
            f"32={dense[(name, seed, 32)]:.2f},"
            f"64={dense[(name, seed, 64)]:.2f},"
            f"128={dense[(name, seed, 128)]:.2f}]"
            for name in DENSE_TRANSFORMS))
    for seed in SPARSE_SEEDS:
        lines.append(f"sparse seed {seed}: " + " ".join(
            f"{name}[64={sparse[(name, seed, 64)]:.2f},"
            f"128={sparse[(name, seed, 128)]:.2f}]"
            for name in SPARSE_TRANSFORMS))
    text = "\n".join(lines) + "\n"
    (out_dir / "analysis-v10.txt").write_text(text)
    print(text)
    return 0 if go else 1


if __name__ == "__main__":
    sys.exit(main())
