"""Score realistic-cohort MiCall consensus tables against the hidden truth.

For every generating haplotype, the best final MAX consensus by local
alignment gives a reconstructed fraction (aligned truth span over truth
length) and an identity (identical columns over aligned columns). A truth is
reconstructed at the synthetic admission thresholds: fraction >= 0.9 and
identity >= 0.5. A case is reconstructed by an arm when every truth with
frequency >= 0.15 is.

    python -m benchmarks.realistic.score COHORT_DIR RUN_DIR > scores.jsonl
"""
import csv
import json
import sys
from pathlib import Path

FRACTION, IDENTITY, MINIMUM_FREQUENCY = 0.9, 0.5, 0.15


def _aligner():
    from Bio.Align import PairwiseAligner
    aligner = PairwiseAligner()
    aligner.mode = "local"
    aligner.match_score, aligner.mismatch_score = 1, -1
    aligner.open_gap_score, aligner.extend_gap_score = -2, -1
    return aligner


def truths(case):
    out, name = [], None
    for line in (case / "hidden-truth" / "haplotypes.fasta").read_text().splitlines():
        if line.startswith(">"):
            name = float(line.split("frequency=")[1])
        elif line:
            out.append((name, line.strip()))
    return out


def consensus(table):
    with open(table, newline="") as handle:
        return [r["sequence"].upper() for r in csv.DictReader(handle)
                if r.get("consensus-percent-cutoff") == "MAX" and r.get("sequence")]


def match(aligner, truth, seq):
    from Bio.Seq import Seq
    best = (0.0, 0.0)
    for query in (seq, str(Seq(seq).reverse_complement())):
        alignment = aligner.align(truth, query)[0]
        target, other = alignment.aligned
        span = sum(e - s for s, e in target)
        if not span:
            continue
        identical = sum(sum(a == b for a, b in zip(truth[s:e], query[q:r]))
                        for (s, e), (q, r) in zip(target, other))
        columns = alignment.shape[1]
        fraction = float(target[-1][1] - target[0][0]) / len(truth)
        best = max(best, (fraction, identical / columns))
    return best


def score_case(aligner, case, run):
    record = {"case": case.name}
    for arm in ("iva", "ivanka"):
        table = run / "consensus" / case.name / f"{arm}.conseq.csv"
        seqs = consensus(table) if table.is_file() else []
        per_truth = []
        for frequency, truth in truths(case):
            fraction, identity = max((match(aligner, truth, s) for s in seqs), default=(0.0, 0.0))
            per_truth.append({"frequency": frequency, "fraction": round(fraction, 4),
                              "identity": round(identity, 4)})
        record[arm] = {"truths": per_truth, "consensus_count": len(seqs),
                       "reconstructed": bool(seqs) and all(
                           t["fraction"] >= FRACTION and t["identity"] >= IDENTITY
                           for t in per_truth if t["frequency"] >= MINIMUM_FREQUENCY)}
    return record


def main(argv):
    cohort, run = Path(argv[1]), Path(argv[2])
    aligner = _aligner()
    for case in sorted(p for p in cohort.iterdir() if p.is_dir()):
        print(json.dumps(score_case(aligner, case, run), sort_keys=True), flush=True)


if __name__ == "__main__":
    main(sys.argv)
