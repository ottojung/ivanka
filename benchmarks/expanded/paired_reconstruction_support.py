"""Reference-blind evidence comparison of two reconstructed sequence sets.

A diagnostic, not a qualification metric or truth oracle. Exact exclusive
k-mers supported by the original quality-qualified paired reads are local
evidence, not proof of global phasing, repeat multiplicity, or independent
molecules. Count each FASTQ pair once per k-mer and once per support category.
No sequence, read identifier or private path is emitted.
"""
import argparse
import csv
import json
from collections import Counter
from itertools import zip_longest
from pathlib import Path
import statistics

from benchmarks.attest_remap_fastq_provenance import fastq, digest

BASES = frozenset("ACGT")
COMP = str.maketrans("ACGT", "TGCA")
SCHEMA = "ivanka.paired-reconstruction-support.v1"


def reverse(word):
    return word.translate(COMP)[::-1]


def anchors(sequences, k):
    if type(k) is not int or k < 1:
        raise ValueError("positive integer k required")
    words = set()
    for seq in sequences:
        seq = seq.upper()
        for i in range(len(seq)-k+1):
            word = seq[i:i+k]
            if set(word) <= BASES:
                words.add(min(word, reverse(word)))
    return words


def exclusive_sets(left, right, k):
    a, b = anchors(left, k), anchors(right, k)
    return (a-b, b-a), len(a & b)


def qualified_hits(read, quality, k, threshold, lookup):
    """Lookup only precomputed exact anchors; ignore all low-quality windows."""
    if len(read) != len(quality):
        raise ValueError("sequence and quality lengths differ")
    bad = [ord(q)-33 < threshold for q in quality]
    count = sum(bad[:k])
    hits = set()
    for i in range(len(read)-k+1):
        if i:
            count += bad[i+k-1]-bad[i-1]
        if not count:
            word = lookup.get(read[i:i+k])
            if word is not None:
                hits.add(word)
    return hits


def compare(left, right, pairs, *, k=31, minimum_quality=20):
    """Accept an iterable of ((sequence, quality), (sequence, quality))."""
    if type(minimum_quality) is not int or not 0 <= minimum_quality <= 93:
        raise ValueError("minimum Phred must be in [0,93]")
    exclusive, shared = exclusive_sets(left, right, k)
    lookup = {s: s for values in exclusive for s in values}
    lookup.update({reverse(s): s for values in exclusive for s in values})
    count = Counter()
    categories = Counter()
    seen = 0
    for one, two in pairs:
        seen += 1
        hits = qualified_hits(*one, k, minimum_quality, lookup)
        hits.update(qualified_hits(*two, k, minimum_quality, lookup))
        count.update(hits)
        a, b = (bool(hits & values) for values in exclusive)
        categories["both" if a and b else "left_only" if a else
                   "right_only" if b else "neither"] += 1
    if not seen:
        raise ValueError("no original read pairs")
    summaries = []
    for values in exclusive:
        depths = [count[word] for word in values]
        summaries.append({"distinct_exclusive": len(values),
                          "supported_ge1": sum(x >= 1 for x in depths),
                          "supported_ge5": sum(x >= 5 for x in depths),
                          "supported_ge10": sum(x >= 10 for x in depths),
                          "median_supporting_pairs": statistics.median(depths) if depths else None,
                          "max_supporting_pairs": max(depths, default=None)})
    return {"schema": SCHEMA, "k": k, "minimum_phred": minimum_quality,
            "read_pairs": seen, "shared_distinct": shared,
            "left": summaries[0], "right": summaries[1],
            "pair_categories": {key: categories[key] for key in
                                ("left_only", "right_only", "both", "neither")},
            "interpretation": "Local exact read-pair support, not global phase, repeat copy number or independent molecules."}


def paired_fastq(left, right):
    if left.resolve() == right.resolve():
        raise ValueError("FASTQ mates must be distinct files")
    for a, b in zip_longest(fastq(left, 1), fastq(right, 2)):
        if a is None or b is None or a[0] != b[0]:
            raise ValueError("mismatched FASTQ mate identifiers or counts")
        yield a[1:], b[1:]


def max_sequences(path, longest=False):
    with path.open(newline="") as f:
        seqs = [r["sequence"].upper() for r in csv.DictReader(f)
                if r.get("consensus-percent-cutoff") == "MAX" and r.get("sequence")]
    if not seqs:
        raise ValueError("missing MAX sequences")
    # Keep all tied longest sequences rather than arbitrary CSV ordering.
    return [s for s in seqs if len(s) == max(map(len, seqs))] if longest else seqs


def authenticated(paths, expected, *, k=31, minimum_quality=20, longest=False):
    """Require exact pinned input bytes before and after streaming readback."""
    keys = ("left_consensus", "right_consensus", "read1", "read2")
    if set(paths) != set(keys) or set(expected) != set(keys):
        raise ValueError("four explicit input paths and SHA-256 pins required")
    paths = {key: Path(path) for key, path in paths.items()}
    def check():
        for key, p in paths.items():
            if (not p.is_file() or p.is_symlink()
                    or digest(p) != expected[key]):
                raise ValueError("input digest mismatch: " + key)
    check()
    left, right = (max_sequences(paths[key], longest=longest) for key in keys[:2])
    result = compare(left, right, paired_fastq(paths["read1"], paths["read2"]),
                     k=k, minimum_quality=minimum_quality)
    check()
    return {**result, "input_sha256": expected,
            "consensus_scope": "longest_MAX" if longest else "all_MAX",
            "consensus_count": {"left": len(left), "right": len(right)}}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    keys = ("left_consensus", "right_consensus", "read1", "read2")
    for key in keys:
        p.add_argument("--"+key.replace("_", "-"), required=True, type=Path)
        p.add_argument("--"+key.replace("_", "-")+"-sha256", required=True)
    p.add_argument("--k", type=int, default=31)
    p.add_argument("--minimum-quality", type=int, default=20)
    p.add_argument("--longest", action="store_true")
    p.add_argument("--out", required=True, type=Path)
    args = p.parse_args()
    result = authenticated({key: getattr(args, key) for key in keys},
                           {key: getattr(args, key+"_sha256") for key in keys},
                           k=args.k, minimum_quality=args.minimum_quality, longest=args.longest)
    with args.out.open("x") as f:
        json.dump(result, f, sort_keys=True, indent=2)
        f.write("\n")


if __name__ == "__main__":
    main()
