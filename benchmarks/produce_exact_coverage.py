"""Run MiCall's exact_coverage calculation on the longest final MAX contig.

This intentionally reproduces analyze_kive_batches.calculate_exact_coverage_file:
one longest consensus, all original paired FASTQ read ends, exact matches,
and overlap-size=70. It does NOT use approximate Bowtie2 depth. Requires a
MiCall Python environment. The generated CSV is optional diagnostic evidence
and may be computed after benchmark timing is frozen.
"""
import argparse
import csv
import hashlib
import statistics
from io import StringIO
from pathlib import Path


def longest_max_conseq(conseq_file):
    with Path(conseq_file).open(newline="") as reader:
        rows = list(csv.DictReader(reader))
    sequences = []
    for row in rows:
        if row.get("consensus-percent-cutoff") != "MAX":
            continue
        name = row.get("seed") or row.get("region") or ""
        seq = (row.get("sequence") or "").upper()
        if seq and "unknown" not in name.lower():
            sequences.append((name, seq))
    if not sequences:
        raise ValueError("no final MAX consensus available for exact coverage")
    # Stable first-longest selection, as in Kive's largest-conseq metric.
    return max(sequences, key=lambda x: len(x[1]))


def summarize(values):
    """Distribution and positional profile of exact per-base read placements."""
    depths = [int(v) for v in values]
    n = len(depths)
    if not n:
        raise ValueError("empty final MAX consensus")
    ordered = sorted(depths)
    zeros = sum(v == 0 for v in depths)
    longest = run = 0
    for value in depths:
        run = run + 1 if value == 0 else 0
        longest = max(longest, run)
    samples = [ordered[round((n - 1) * q / 100)]
               for q in (0, 10, 25, 50, 75, 90, 100)]
    # A fixed number of genomic-position bins is compact and private.
    step = max(1, (n + 63) // 64)
    profile = [sum(depths[i:i + step]) / len(depths[i:i + step])
               for i in range(0, n, step)]
    return {
        "length": n, "mean": sum(depths) / n,
        "median": statistics.median(ordered),
        "minimum": ordered[0], "maximum": ordered[-1],
        "quantiles": dict(zip(("p0", "p10", "p25", "p50",
                               "p75", "p90", "p100"), samples)),
        "zero_count": zeros, "zero_fraction": zeros / n,
        "longest_zero_run": longest,
        "breadth_ge_1": 1 - zeros / n,
        "breadth_ge_3": sum(x >= 3 for x in depths) / n,
        "breadth_ge_10": sum(x >= 10 for x in depths) / n,
        "breadth_ge_100": sum(x >= 100 for x in depths) / n,
        "depth_profile": profile,
    }


def split_uncovered(depths, spans):
    """Split exact-coverage zero positions by adjacent soft-clip evidence.

    ``spans`` are merged half-open reference intervals clipped by primary
    alignments against the same selected contig. A zero position inside a
    span is a soft-clipped gap; every other zero is an interior hole. Clip
    overhang beyond either contig edge is clamped: those reference positions
    do not exist in the track. Callers must reject spans whose coordinates
    belong to a different sequence.
    """
    length = len(depths)
    clipped = set()
    for start, end in spans:
        if not (type(start) is int and type(end) is int
                and 0 <= start <= end):
            raise ValueError("invalid soft-clip reference span")
        clipped.update(range(max(0, start), min(length, end)))
    zeros = sum(depth == 0 for depth in depths)
    soft = sum(depth == 0 and index in clipped
               for index, depth in enumerate(depths))
    return {"soft_clipped_zero_count": soft,
            "interior_zero_count": zeros - soft}


def generate(fastq1, fastq2, conseq, output, overlap_size=70, *, calculate=None,
             soft_clip_spans=None):
    """Write both exact tracks and summarize them.

    ``soft_clip_spans`` optionally maps reference names to ``length`` and
    merged ``spans`` from a SAM aligned to the same final consensus. When the
    selected contig is present with a known length equal to the consensus
    length, the summary splits uncovered bases into soft-clipped and interior
    counts; otherwise both fields stay null. An unknown length cannot prove
    that the span coordinates refer to this sequence, so it is not accepted
    as a match. ``soft_clip_split_status`` records which case applied
    (``measured``, ``no_sam_evidence``, ``reference_absent``,
    ``reference_length_unknown`` or ``reference_length_mismatch``) so a null
    is never mistaken for a measured zero.
    """
    name, sequence = longest_max_conseq(conseq)
    if calculate is None:
        from micall.utils.exact_coverage import calculate_exact_coverage
        calculate = calculate_exact_coverage
    # MiCall's read_contigs recognizes 'ref' and 'sequence' column names.
    stream = StringIO()
    writer = csv.DictWriter(stream, ["ref", "sequence"], lineterminator="\n")
    writer.writeheader()
    writer.writerow({"ref": "longest_MAX", "sequence": sequence})
    stream.seek(0)
    bases, inner, _ = calculate(
        Path(fastq1), Path(fastq2), stream, overlap_size=overlap_size)
    values = bases["longest_MAX"]
    overlapped = inner["longest_MAX"]
    with Path(output).open("x", newline="") as out:
        writer = csv.DictWriter(
            out, ["contig", "position", "exact_coverage",
                  "exact_coverage_overlapped"],
            lineterminator="\n")
        writer.writeheader()
        for position, (depth, internal) in enumerate(
                zip(values, overlapped), 1):
            writer.writerow({"contig": name, "position": position,
                             "exact_coverage": int(depth),
                             "exact_coverage_overlapped": int(internal)})
    full, internal = summarize(values), summarize(overlapped)
    # A null split always carries why it is null: absent clip evidence is a
    # different observation from evidence that cannot be tied to this
    # sequence, and neither is a measured zero.
    split = {"soft_clipped_zero_count": None, "interior_zero_count": None,
             "soft_clip_split_status": "no_sam_evidence"}
    if soft_clip_spans is not None:
        split["soft_clip_split_status"] = "reference_absent"
        if name in soft_clip_spans:
            clipped = soft_clip_spans[name]
            if clipped["length"] is None:
                split["soft_clip_split_status"] = "reference_length_unknown"
            elif clipped["length"] != len(values):
                split["soft_clip_split_status"] = "reference_length_mismatch"
            else:
                split.update(split_uncovered(values, clipped["spans"]))
                split["soft_clip_split_status"] = "measured"
    return {"contig": name, "bases": len(values),
            "uncovered": full["zero_count"],
            "selected_sequence_sha256": hashlib.sha256(
                sequence.encode()).hexdigest(),
            "overlap_size": overlap_size,
            "tracks": {"exact_coverage": full,
                       "exact_coverage_overlapped": internal},
            **split}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("fastq1", type=Path)
    p.add_argument("fastq2", type=Path)
    p.add_argument("conseq_csv", type=Path)
    p.add_argument("output_csv", type=Path)
    p.add_argument("--overlap-size", type=int, default=70)
    args = p.parse_args(argv)
    if args.overlap_size < 0:
        p.error("overlap size must not be negative")
    print(generate(args.fastq1, args.fastq2, args.conseq_csv,
                   args.output_csv, args.overlap_size))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
