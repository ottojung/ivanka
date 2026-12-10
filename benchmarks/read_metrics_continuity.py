"""Rigorous read-supported continuity diagnostics; experimental v3, not a gate.

The v1 public continuity scalar assigns every reliable read k-mer the
longest duplicate-free supported window covering it and averages over read
words.  This module keeps that frozen evaluator untouched but exposes the
distinctions the average hides:

* maximal duplicate-free assembly segments of reliable k-mers joined by
  reliable (k+1)-mers, with explicit counts of unsupported joins and
  repeat breaks;
* nonredundant credit: identical segments count once and shared backbone
  k-mers are credited once, while a genuine variant segment is credited for
  its distinguishing k-mers and counted as a variant;
* total and longest supported length, assembly coverage and reliable
  read-word coverage, so no single N50-like number stands alone;
* a junction-supported fraction: of the distinct assembly junctions between
  two reliable k-mers, the share whose spanning (k+1)-mer is itself a
  reliable read link.  The k-mer intersection fractions above cannot fall
  when an unsupported join splits a segment; this one can.

Every definition is a set or count, not a fitted heuristic.  The evaluator
uses the same original-pair sample, adapter policy, canonical strand-aware
k-mers and bounded inputs as the frozen v1 oracle.  Read-only links do not
establish long-range phase across repeats or variants; nothing here claims
a haplotype.

Version 3 adds the junction fraction and its two counts to the version 2
report.  Version 2 reports are retained science: ``validate`` accepts them
byte-for-byte under their own schema and policy, and every version 2 count
and value keeps its exact meaning.
"""
import argparse
from collections import Counter
from dataclasses import asdict
import hashlib
import json
import math

from benchmarks.read_metrics_oracle import (
    AMBIGUOUS, DNA, Config, bounded_fasta, canonical, original_pair_sample,
    trim_adapter, windows,
)

SCHEMA = "read-metrics-continuity-support-v3"
POLICY = "read-metrics-continuity-support-v3"
V2_SCHEMA = "read-metrics-continuity-support-v2"
V2_POLICY = "read-metrics-continuity-support-v2"
VALUES = (
    "nonredundant_supported_nt",
    "longest_supported_segment_nt",
    "assembly_supported_fraction",
    "read_word_covered_fraction",
    "junction_supported_fraction",
)
V2_VALUES = (
    "nonredundant_supported_nt",
    "longest_supported_segment_nt",
    "assembly_supported_fraction",
    "read_word_covered_fraction",
)
COUNTS = (
    "pairs",
    "distinct_molecules",
    "duplicate_pairs",
    "adapter_trimmed_mates",
    "observed_read_kmers",
    "reliable_read_kmers",
    "reliable_links",
    "assembly_kmers",
    "assembly_ambiguous_windows",
    "read_rejected_windows",
    "runs",
    "distinct_segments",
    "credited_segments",
    "variant_segments",
    "credited_novel_kmers",
    "credited_novel_blocks",
    "credited_supported_bases",
    "supported_assembly_kmers",
    "covered_reliable_read_kmers",
    "longest_supported_segment_nt",
    "unsupported_joins",
    "repeat_breaks",
    "observed_junctions",
    "supported_junctions",
)
V2_COUNTS = (
    "pairs",
    "distinct_molecules",
    "duplicate_pairs",
    "adapter_trimmed_mates",
    "observed_read_kmers",
    "reliable_read_kmers",
    "reliable_links",
    "assembly_kmers",
    "assembly_ambiguous_windows",
    "read_rejected_windows",
    "runs",
    "distinct_segments",
    "credited_segments",
    "variant_segments",
    "credited_novel_kmers",
    "credited_novel_blocks",
    "credited_supported_bases",
    "supported_assembly_kmers",
    "covered_reliable_read_kmers",
    "longest_supported_segment_nt",
    "unsupported_joins",
    "repeat_breaks",
)


def _validate_read(seq, qual):
    if (not seq or len(seq) != len(qual) or set(seq) - (DNA | {"N"})
            or any(not 33 <= ord(q) <= 126 for q in qual)):
        raise ValueError("invalid paired read")


def _molecule_identity(left, right):
    """Opaque digest of both trimmed mates; identifiers never leave here."""
    parts = []
    for seq, qual in (left, right):
        for text in (seq, qual):
            raw = text.encode()
            parts.append(len(raw).to_bytes(8, "big") + raw)
    return hashlib.sha256(b"\0".join(parts)).digest()


def _rejected_windows(seq, qual, k, min_q):
    """Count k-windows omitted for a non-ACGT base or insufficient Phred."""
    if k > len(seq):
        return 0
    bad = [c not in DNA or ord(q) - 33 < min_q for c, q in zip(seq, qual)]
    invalid = sum(bad[:k])
    total = 0
    for i in range(len(seq) - k + 1):
        if i:
            invalid += bad[i + k - 1] - bad[i - 1]
        total += invalid > 0
    return total


def _assembly_sequences(contigs, cfg):
    """Distinct canonical ACGT sequences, exact RC duplicates collapsed once.

    Returns the sequences and the number of k-windows containing a non-ACGT
    base.  Ambiguous windows are excluded from the k-mer walk and counted, so
    an N-rich assembly is visible rather than silent; they are not part of the
    distinct assembly k-mer denominator.
    """
    sequences = set()
    bases = 0
    for seq in contigs:
        seq = seq.upper().translate(AMBIGUOUS)
        if set(seq) - (DNA | {"N"}):
            raise ValueError("assembly contains unsupported nucleotide symbols")
        bases += len(seq)
        if bases > cfg.max_assembly_bases:
            raise ValueError("assembly base budget exceeded")
        if seq:
            sequences.add(canonical(seq))
    ambiguous = 0
    for seq in sorted(sequences):
        for i in range(max(0, len(seq) - cfg.k + 1)):
            if set(seq[i:i + cfg.k]) - DNA:
                ambiguous += 1
    return sorted(sequences), ambiguous


def _read_support(pairs, cfg):
    """One bounded pass over the shared sample, counting molecules only.

    A k-mer or (k+1)-mer link is supported by a distinct original molecule,
    not by a read record or an occurrence.  Exact duplicate pairs are
    collapsed by an opaque digest; the digest set is bounded by
    ``max_pairs`` and never written to disk.
    """
    kcounts, lcounts = Counter(), Counter()
    molecules = set()
    pairs_seen = duplicates = trimmed_mates = rejected = 0
    for left, right in pairs:
        if pairs_seen >= cfg.max_pairs:
            raise ValueError("pair budget exceeded: explicitly sample upstream")
        _validate_read(*left)
        _validate_read(*right)
        pairs_seen += 1
        ltrim = trim_adapter(left, cfg.adapter_trim_min)
        rtrim = trim_adapter(right, cfg.adapter_trim_min)
        trimmed_mates += (ltrim != left) + (rtrim != right)
        left, right = ltrim, rtrim
        identity = _molecule_identity(left, right)
        if identity in molecules:
            duplicates += 1
            continue
        molecules.add(identity)
        kwords, lwords = set(), set()
        for seq, qual in (left, right):
            kwords.update(word for _, word in windows(seq, cfg.k, qual, cfg.min_q))
            lwords.update(word for _, word in windows(seq, cfg.k + 1, qual, cfg.min_q))
            rejected += _rejected_windows(seq, qual, cfg.k, cfg.min_q)
        kcounts.update(kwords)
        lcounts.update(lwords)
        if len(kcounts) + len(lcounts) > cfg.max_unique_windows:
            raise ValueError("distinct read-window budget exceeded")
    return kcounts, lcounts, pairs_seen, len(molecules), duplicates, trimmed_mates, rejected


def _segments(seq, k, reliable, links):
    """Maximal duplicate-free runs of reliable k-mers joined by reliable links.

    A run breaks at an unreliable k-mer, a missing (ambiguous) window, a
    junction whose (k+1)-mer is not reliable, and a repeated canonical k-mer
    (which would otherwise let a repeat pad the length).  Unsupported joins
    and repeat breaks are counted separately so a false join is not confused
    with a repeat.
    """
    segments = []
    run = []
    seen = set()
    unsupported = repeats = 0

    def finish():
        if run:
            start, end = run[0][0], run[-1][0]
            segments.append((start, end, tuple(word for _, word in run)))
            run.clear()
            seen.clear()

    previous = -2
    for i, word in windows(seq, k):
        if word not in reliable:
            finish()
            previous = -2
            continue
        if i != previous + 1:
            finish()
        elif word in seen:
            repeats += 1
            finish()
        elif canonical(seq[i - 1:i + k]) not in links:
            unsupported += 1
            finish()
        run.append((i, word))
        seen.add(word)
        previous = i
    finish()
    return segments, unsupported, repeats


def _junction_support(assembly, reliable, links, k):
    """Distinct reliable-k-mer junctions and how many are read-link supported.

    A junction is the pair of consecutive k-mer windows starting at one
    position; it is identified by its canonical spanning (k+1)-mer, so the
    same junction in a repeat or in two contigs counts once. It is observed
    when both flanking k-mers are reliable and supported when that spanning
    (k+1)-mer is a reliable read link. Ambiguous windows are skipped by
    ``windows``, exactly as in the segment walk, so they never create a
    junction. Returns ``(observed, supported)``.
    """
    observed, supported = set(), set()
    for seq in assembly:
        for i, left in windows(seq, k):
            if left not in reliable or i + k >= len(seq):
                continue
            right = canonical(seq[i + 1:i + k + 1])
            if right not in reliable:
                continue
            junction = canonical(seq[i:i + k + 1])
            observed.add(junction)
            if junction in links:
                supported.add(junction)
    return len(observed), len(supported)


def _union_length(intervals):
    """Length of the union of half-open ``(start, end)`` intervals per sequence."""
    total = 0
    for spans in intervals.values():
        spans.sort()
        start, end = spans[0]
        for left, right in spans[1:]:
            if left <= end:
                end = max(end, right)
            else:
                total += end - start
                start, end = left, right
        total += end - start
    return total


def _credit(records, k):
    """Greedy longest-first nonredundant credit over distinct segments.

    Returns the number of credited segments, variant segments (partially
    overlapping an already credited one), novel k-mers, contiguous novel
    blocks and the union of assembly bases covered by credited novel k-mers.
    A duplicate or contained segment contributes nothing; a genuine variant
    contributes exactly its distinguishing k-mers.  Base spans from adjacent
    or overlapping blocks are merged before counting, so a false join cannot
    add phantom length that the assembly does not contain.
    """
    credited = set()
    segments = variants = novel_kmers = blocks = 0
    intervals = {}
    for _, (_, words, seq, start) in sorted(
            records.items(), key=lambda item: (-item[1][0], item[0])):
        flags = [word not in credited for word in words]
        count = sum(flags)
        if not count:
            continue
        credited.update(word for word, flag in zip(words, flags, strict=True) if flag)
        segments += 1
        variants += count < len(words)
        novel_kmers += count
        blocks += sum(1 for i, flag in enumerate(flags)
                      if flag and (i == 0 or not flags[i - 1]))
        intervals.setdefault(seq, []).extend(
            (start + index, start + index + k)
            for index, flag in enumerate(flags) if flag)
    return segments, variants, novel_kmers, blocks, _union_length(intervals)


def evaluate(contigs, pairs, cfg=Config()):
    """Score one assembly against a shared original-pair sample.

    ``pairs`` yields ``((sequence, ASCII Phred+33), (...))`` exactly like the
    frozen v1 oracle.  Missing is never zero: with no sampled pairs, or no
    usable read k-mer at all, every value is unavailable.  With usable reads
    but none reaching the reliability threshold the supported totals are
    zero by definition of the threshold, and read-word coverage is
    unavailable rather than claimed.
    """
    assembly, ambiguous = _assembly_sequences(contigs, cfg)
    assembly_words = {word for seq in assembly for _, word in windows(seq, cfg.k)}
    kcounts, lcounts, n, molecules, duplicates, trimmed, rejected = _read_support(pairs, cfg)
    observed = set(kcounts)
    threshold = cfg.min_pairs
    reliable = {word for word, support in kcounts.items() if support >= threshold}
    links = {word for word, support in lcounts.items() if support >= threshold}
    records = {}
    supported = set()
    unsupported = repeats = runs = 0
    for seq in assembly:
        segments, joins, repeat = _segments(seq, cfg.k, reliable, links)
        unsupported += joins
        repeats += repeat
        runs += len(segments)
        for start, end, words in segments:
            identity = canonical(seq[start:end + cfg.k])
            records.setdefault(identity, (end - start + cfg.k, words, seq, start))
            supported.update(words)
    credited, variants, novel_kmers, blocks, supported_nt = _credit(records, cfg.k)
    longest = max((span for span, *_ in records.values()), default=0)
    covered = len(reliable & supported)
    junctions, supported_junctions = _junction_support(
        assembly, reliable, links, cfg.k)
    available = bool(observed)
    values = dict.fromkeys(VALUES)
    if available:
        values = {
            "nonredundant_supported_nt": supported_nt,
            "longest_supported_segment_nt": longest,
            "assembly_supported_fraction": (len(supported) / len(assembly_words)
                                            if assembly_words else None),
            "read_word_covered_fraction": covered / len(reliable) if reliable else None,
            "junction_supported_fraction": (supported_junctions / junctions
                                            if junctions else None),
        }
    return {
        "schema": SCHEMA,
        "policy": POLICY,
        "qualification_claim": False,
        "config": asdict(cfg),
        "status": ("no_reads" if not n else "measured" if available
                   else "no_usable_reads"),
        "counts": {
            "pairs": n,
            "distinct_molecules": molecules,
            "duplicate_pairs": duplicates,
            "adapter_trimmed_mates": trimmed,
            "observed_read_kmers": len(observed),
            "reliable_read_kmers": len(reliable),
            "reliable_links": len(links),
            "assembly_kmers": len(assembly_words),
            "assembly_ambiguous_windows": ambiguous,
            "read_rejected_windows": rejected,
            "runs": runs,
            "distinct_segments": len(records),
            "credited_segments": credited,
            "variant_segments": variants,
            "credited_novel_kmers": novel_kmers,
            "credited_novel_blocks": blocks,
            "credited_supported_bases": supported_nt,
            "supported_assembly_kmers": len(supported),
            "covered_reliable_read_kmers": covered,
            "longest_supported_segment_nt": longest,
            "unsupported_joins": unsupported,
            "repeat_breaks": repeats,
            "observed_junctions": junctions,
            "supported_junctions": supported_junctions,
        },
        "values": values,
    }


def validate(report):
    """Check schema, exact count identities and documented missingness.

    Accepts a retained version 2 report under its own schema and policy, or a
    current version 3 report.  Version 2 reports cannot carry version 3 keys
    and version 3 reports must carry them, so a relabelled or hybrid report
    fails closed.
    """
    base = {"schema", "policy", "qualification_claim", "config",
            "status", "counts", "values"}
    if (not isinstance(report, dict)
            or report.get("qualification_claim") is not False
            or set(report) not in (base, base | {"sampling"})
            or not isinstance(report.get("counts"), dict)
            or not isinstance(report.get("values"), dict)):
        raise ValueError("invalid continuity support report")
    if (report.get("schema"), report.get("policy")) == (V2_SCHEMA, V2_POLICY):
        expected_counts, expected_values = V2_COUNTS, V2_VALUES
    elif (report.get("schema"), report.get("policy")) == (SCHEMA, POLICY):
        expected_counts, expected_values = COUNTS, VALUES
    else:
        raise ValueError("invalid continuity support report")
    if (set(report["counts"]) != set(expected_counts)
            or set(report["values"]) != set(expected_values)):
        raise ValueError("invalid continuity support report")
    if not isinstance(report["config"], dict):
        raise ValueError("invalid continuity support configuration")
    try:
        config = Config(**report["config"])
    except (TypeError, ValueError) as error:
        raise ValueError("invalid continuity support configuration") from error
    if (report["config"] != asdict(config)
            or any(type(report["config"][name]) is not type(value)
                   for name, value in asdict(Config()).items())):
        raise ValueError("continuity support configuration is not canonical")
    if "sampling" in report:
        sampling = report["sampling"]
        if (not isinstance(sampling, dict)
                or set(sampling) != {"method", "original_pair_count"}
                or sampling["method"] != "bottom-k"
                or type(sampling["original_pair_count"]) is not int
                or sampling["original_pair_count"] < 0
                or (report["counts"].get("pairs") != min(config.max_pairs,
                                                         sampling["original_pair_count"])
                    if isinstance(report.get("counts"), dict)
                    and type(report["counts"].get("pairs")) is int else True)):
            raise ValueError("invalid continuity support sampling record")
    counts, values = report["counts"], report["values"]
    if not all(type(counts[key]) is int and counts[key] >= 0
               for key in expected_counts):
        raise ValueError("invalid continuity support count")
    n = counts["pairs"]
    k = config.k
    if (counts["distinct_molecules"] + counts["duplicate_pairs"] != n
            or counts["reliable_read_kmers"] > counts["observed_read_kmers"]
            or counts["covered_reliable_read_kmers"] > counts["reliable_read_kmers"]
            or counts["supported_assembly_kmers"] > counts["assembly_kmers"]
            or not counts["credited_segments"] <= counts["distinct_segments"] <= counts["runs"]
            or counts["variant_segments"] > counts["credited_segments"]
            or not counts["credited_segments"] <= counts["credited_novel_kmers"]
            or not counts["credited_segments"] <= counts["credited_novel_blocks"]
            or counts["credited_novel_blocks"] > counts["credited_novel_kmers"]
            or counts["credited_novel_kmers"] > counts["supported_assembly_kmers"]
            or not (counts["credited_novel_kmers"] <= counts["credited_supported_bases"]
                    <= counts["credited_novel_kmers"]
                    + (k - 1) * counts["credited_novel_blocks"])):
        raise ValueError("continuity support count identity differs")
    if counts["runs"] == 0:
        if (counts["longest_supported_segment_nt"] or counts["distinct_segments"]
                or counts["credited_segments"] or counts["variant_segments"]
                or counts["credited_novel_kmers"] or counts["credited_novel_blocks"]
                or counts["credited_supported_bases"]
                or counts["supported_assembly_kmers"]
                or counts["covered_reliable_read_kmers"]):
            raise ValueError("empty continuity segment set has nonzero credit")
    elif (counts["longest_supported_segment_nt"] < k
          or counts["longest_supported_segment_nt"] > counts["credited_supported_bases"]):
        raise ValueError("continuity segment length differs from credited bases")
    if report["schema"] == SCHEMA and not (
            0 <= counts["supported_junctions"] <= counts["observed_junctions"]
            and counts["supported_junctions"] <= counts["reliable_links"]
            and (counts["runs"] or not counts["observed_junctions"])):
        raise ValueError("continuity junction identity differs")
    observed = counts["observed_read_kmers"]
    if report["status"] != ("no_reads" if not n else "measured" if observed
                            else "no_usable_reads"):
        raise ValueError("continuity support status differs from denominator")
    available = counts["observed_read_kmers"] > 0
    expected = dict.fromkeys(expected_values)
    if available:
        expected = {
            "nonredundant_supported_nt": counts["credited_supported_bases"],
            "longest_supported_segment_nt": counts["longest_supported_segment_nt"],
            "assembly_supported_fraction": (
                counts["supported_assembly_kmers"] / counts["assembly_kmers"]
                if counts["assembly_kmers"] else None),
            "read_word_covered_fraction": (
                counts["covered_reliable_read_kmers"] / counts["reliable_read_kmers"]
                if counts["reliable_read_kmers"] else None),
        }
        if report["schema"] == SCHEMA:
            expected["junction_supported_fraction"] = (
                counts["supported_junctions"] / counts["observed_junctions"]
                if counts["observed_junctions"] else None)
    if values != expected:
        raise ValueError("continuity support value differs from counts")
    for key, value in values.items():
        if value is None:
            continue
        if key.endswith("_fraction"):
            if (type(value) not in (float, int) or not math.isfinite(value)
                    or not 0 <= value <= 1):
                raise ValueError("invalid continuity support fraction")
        elif type(value) is not int or value < 0:
            raise ValueError("invalid continuity support length")
    if n == 0 and any(value is not None for value in values.values()):
        raise ValueError("no-read sample cannot define continuity")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("assembly", "reads1", "reads2"):
        parser.add_argument("--" + name, required=True)
    defaults = Config()
    for name, value in asdict(defaults).items():
        parser.add_argument("--" + name.replace("_", "-"), type=type(value), default=value)
    args = vars(parser.parse_args())
    assembly, reads1, reads2 = (args.pop(key) for key in ("assembly", "reads1", "reads2"))
    cfg = Config(**args)
    # The shared benchmark sample is bottom-k; a prefix sample is not
    # equivalent and is deliberately not offered here.
    pairs, total = original_pair_sample(reads1, reads2, cfg.max_pairs)
    report = evaluate(bounded_fasta(assembly, cfg.max_assembly_bases), pairs, cfg)
    report["sampling"] = {"method": "bottom-k", "original_pair_count": total}
    print(json.dumps(report, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
