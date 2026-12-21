"""Aggregate read statistics of the real benchmark libraries (Intent 027, milestone 3).

Only aggregate counts leave this process: per-cycle Phred quantiles, read
length counts and an insert-length histogram estimated from mate overlap.
No read bases, identifiers, file names or per-sample records are written.

    python -m benchmarks.realistic.derive_profile --spec PHYSICAL_SPEC.json --out PROFILE.json
"""
import argparse
import gzip
import json
from collections import Counter
from pathlib import Path

RANKS = (1, 3, 5, 7, 9, 11, 13, 15)
COMPLEMENT = str.maketrans("ACGTN", "TGCAN")
ANCHOR = 24
INSERT_BIN = 25


def reverse_complement(seq):
    return seq.translate(COMPLEMENT)[::-1]


def insert_length(r1, r2):
    """Fragment length from the mates' overlap, or None when they do not overlap."""
    other = reverse_complement(r2)
    anchor = other[:ANCHOR]
    if len(anchor) < ANCHOR or "N" in anchor:
        return None
    hit = r1.find(anchor)
    if hit < 0:
        return None
    overlap = len(r1) - hit
    mismatches = sum(a != b for a, b in zip(r1[hit:], other))
    if mismatches > overlap // 20:
        return None
    return hit + len(other)


def quantiles(tally):
    total = sum(tally.values())
    values = []
    for rank in RANKS:
        threshold = (total * rank + 15) // 16
        seen = 0
        for q, n in sorted(tally.items()):
            seen += n
            if seen >= threshold:
                values.append(q)
                break
    return values


def records(path, limit):
    with gzip.open(path, "rt") as handle:
        for _ in range(limit):
            try:
                next(handle)
                seq = next(handle).strip()
                next(handle)
                qual = next(handle).strip()
            except StopIteration:
                return
            yield seq, qual


def build(spec, reads_per_file=2000):
    cases = json.loads(Path(spec).read_text())["cases"]
    lengths = [Counter(), Counter()]
    cycles = [[], []]
    inserts, pairs, overlapping = Counter(), 0, 0
    for case in cases.values():
        folder = Path(case["reads_dir"])
        mates = [records(folder / case["r1"], reads_per_file),
                 records(folder / case["r2"], reads_per_file)]
        for (s1, q1), (s2, q2) in zip(*mates):
            pairs += 1
            for mate, (seq, qual) in enumerate(((s1, q1), (s2, q2))):
                lengths[mate][len(seq)] += 1
                while len(cycles[mate]) < len(qual):
                    cycles[mate].append(Counter())
                for i, symbol in enumerate(qual):
                    cycles[mate][i][ord(symbol) - 33] += 1
            size = insert_length(s1, s2)
            if size is not None:
                overlapping += 1
                inserts[size // INSERT_BIN * INSERT_BIN] += 1
    return {
        "schema": "ivanka.realistic.read_profile.v1",
        "description": ("Aggregate per-cycle Phred quantiles, read lengths and mate-overlap "
                        "insert lengths; no read sequences, identifiers or per-sample records"),
        "sources": f"{len(cases)} physical MiCall benchmark libraries",
        "reads_per_file_max": reads_per_file,
        "pairs": pairs,
        "read_lengths": [{str(k): v for k, v in sorted(c.items())} for c in lengths],
        "quantile_numerators": list(RANKS),
        "quantile_denominator": 16,
        "cycle_quantiles": [[quantiles(t) for t in mate] for mate in cycles],
        "cycle_observations": [[sum(t.values()) for t in mate] for mate in cycles],
        "overlapping_pairs": overlapping,
        "insert_bin": INSERT_BIN,
        "overlap_insert_histogram": {str(k): v for k, v in sorted(inserts.items())},
        "caveat": ("Insert lengths are observed only for overlapping mates (fragments shorter "
                   "than the two reads); longer fragments are counted as pairs minus "
                   "overlapping_pairs."),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--spec", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--reads-per-file", type=int, default=2000)
    args = parser.parse_args()
    profile = build(args.spec, args.reads_per_file)
    args.out.write_text(json.dumps(profile, indent=1, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
