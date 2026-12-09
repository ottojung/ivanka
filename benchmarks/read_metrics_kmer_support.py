"""Rigorous k-mer support diagnostics; experimental, not a gate.

The v1 public k-mer metrics count a read k-mer once per original pair and
then apply one binary reliability threshold.  This module keeps that frozen
evaluator untouched but exposes the distinctions the scalar hides:

* exact-duplicate read pairs are one sequenced molecule, not independent
  evidence, so they contribute at most once to a k-mer's support;
* assembly k-mers are stratified into absent (zero read support), low depth
  (observed but below the explicit reliability threshold) and reliable;
* ambiguous or low-quality windows are counted instead of being silently
  dropped from both sides.

Every definition is a set or count, not a fitted heuristic.  The evaluator
uses the same original-pair sample, adapter policy, canonical strand-aware
k-mers and bounded inputs as the frozen v1 oracle.  It changes no published
metric, qualification rule, MiCall artifact or benchmark schedule.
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

SCHEMA = "read-metrics-kmer-support-v3"
POLICY = "read-metrics-kmer-support-v3"
V2_SCHEMA = "read-metrics-kmer-support-v2"
V2_POLICY = "read-metrics-kmer-support-v2"
VALUES = (
    "molecule_kmer_recall",
    "molecule_kmer_precision",
    "assembly_kmer_observed_fraction",
    "read_kmer_reliable_fraction",
)
COUNTS_V2 = (
    "pairs",
    "distinct_molecules",
    "duplicate_pairs",
    "adapter_trimmed_mates",
    "observed_read_kmers",
    "reliable_read_kmers",
    "assembly_kmers",
    "shared_kmers",
    "assembly_kmers_absent",
    "assembly_kmers_low_depth",
    "assembly_kmers_reliable",
    "assembly_ambiguous_windows",
    "read_rejected_windows",
)
COUNTS = (
    "pairs",
    "distinct_molecules",
    "duplicate_pairs",
    "adapter_trimmed_mates",
    "observed_read_kmers",
    "reliable_read_kmers",
    "assembly_kmers",
    "shared_kmers",
    "assembly_kmers_absent",
    "assembly_kmers_low_depth",
    "assembly_kmers_reliable",
    "assembly_ambiguous_windows",
    "read_rejected_windows",
    "assembly_contigs",
    "assembly_short_contigs",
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


def _assembly_words(contigs, cfg):
    """Distinct canonical ACGT k-mers, exact RC duplicates collapsed once.

    Returns the word set, the number of k-windows containing a non-ACGT
    base, the number of distinct non-empty canonical contigs, and how many
    of those are shorter than ``k``.  Ambiguous windows are excluded from
    the word set but counted, so an N-rich assembly cannot silently shrink
    its own precision denominator.  Contigs shorter than ``k`` yield no
    k-window and no ambiguous window; they are visible only through the
    contig counts, so a short-only assembly is distinct from an empty one.
    """
    sequences = []
    bases = 0
    for seq in contigs:
        seq = seq.upper().translate(AMBIGUOUS)
        if set(seq) - (DNA | {"N"}):
            raise ValueError("assembly contains unsupported nucleotide symbols")
        bases += len(seq)
        if bases > cfg.max_assembly_bases:
            raise ValueError("assembly base budget exceeded")
        if seq:
            sequences.append(canonical(seq))
    distinct = sorted(set(sequences))
    words = set()
    ambiguous = 0
    for seq in distinct:
        for i in range(max(0, len(seq) - cfg.k + 1)):
            window = seq[i:i + cfg.k]
            if set(window) <= DNA:
                words.add(canonical(window))
            else:
                ambiguous += 1
    short = sum(1 for seq in distinct if len(seq) < cfg.k)
    return words, ambiguous, len(distinct), short


def _read_support(pairs, cfg):
    """One bounded pass over the shared sample, counting molecules only.

    A k-mer's support is the number of distinct original molecules that
    contain it, not the number of read records or occurrences.  Exact
    duplicate pairs are collapsed by an opaque digest; the digest set is
    bounded by ``max_pairs`` and never written to disk.
    """
    counts = Counter()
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
        words = set()
        for seq, qual in (left, right):
            words.update(word for _, word in windows(seq, cfg.k, qual, cfg.min_q))
            rejected += _rejected_windows(seq, qual, cfg.k, cfg.min_q)
        counts.update(words)
        if len(counts) > cfg.max_unique_windows:
            raise ValueError("distinct read-window budget exceeded")
    return counts, pairs_seen, len(molecules), duplicates, trimmed_mates, rejected


def evaluate(contigs, pairs, cfg=Config()):
    """Score one assembly against a shared original-pair sample.

    ``pairs`` yields ``((sequence, ASCII Phred+33), (...))`` exactly like the
    frozen v1 oracle.  Missing is never zero: with no sampled pairs every
    fraction is unavailable, while an empty-but-valid assembly has recall
    zero and an undefined precision with a nonempty reliable read set.
    With sampled pairs but no usable read k-mer (every window ambiguous,
    low quality or shorter than ``k``) every fraction is likewise
    unavailable and the assembly support strata are unavailable, never
    "all absent".  Production reliability is ``k=31``, Phred ``>=15``
    throughout, and at least ``min_pairs=3`` distinct molecules; the exact
    configured values are in the report's ``config``.
    """
    assembly, ambiguous, contigs, short = _assembly_words(contigs, cfg)
    counts, n, molecules, duplicates, trimmed, rejected = _read_support(pairs, cfg)
    observed = set(counts)
    threshold = cfg.min_pairs
    reliable = {word for word, support in counts.items() if support >= threshold}
    shared = reliable & assembly
    if n and observed:
        absent = sum(counts.get(word, 0) == 0 for word in assembly)
        low = sum(0 < counts.get(word, 0) < threshold for word in assembly)
        strata_reliable = len(assembly) - absent - low
    else:
        # Support cannot be classified without a sampled pair or without a
        # single usable read k-mer: unavailable, never "absent" (which would
        # turn missing reads into zero evidence).  Retained v2 reports used
        # all-absent strata when pairs existed but no read word was usable;
        # v3 reports use unavailable strata there.
        absent = low = strata_reliable = None
    values = {
        "molecule_kmer_recall": len(shared) / len(reliable) if reliable else None,
        "molecule_kmer_precision": (len(shared) / len(assembly)
                                    if reliable and assembly else None),
        # No usable read word is missing evidence, not proof of absence.
        "assembly_kmer_observed_fraction": ((len(assembly) - absent) / len(assembly)
                                            if observed and assembly else None),
        "read_kmer_reliable_fraction": len(reliable) / len(observed) if observed else None,
    }
    return {
        "schema": SCHEMA,
        "policy": POLICY,
        "qualification_claim": False,
        "config": asdict(cfg),
        "status": "measured" if n else "no_reads",
        "counts": {
            "pairs": n,
            "distinct_molecules": molecules,
            "duplicate_pairs": duplicates,
            "adapter_trimmed_mates": trimmed,
            "observed_read_kmers": len(observed),
            "reliable_read_kmers": len(reliable),
            "assembly_kmers": len(assembly),
            "shared_kmers": len(shared),
            "assembly_kmers_absent": absent,
            "assembly_kmers_low_depth": low,
            "assembly_kmers_reliable": strata_reliable,
            "assembly_ambiguous_windows": ambiguous,
            "read_rejected_windows": rejected,
            "assembly_contigs": contigs,
            "assembly_short_contigs": short,
        },
        "values": values,
    }


def _expected_values(counts):
    return {
        "molecule_kmer_recall": (counts["shared_kmers"] / counts["reliable_read_kmers"]
                                 if counts["reliable_read_kmers"] else None),
        "molecule_kmer_precision": (counts["shared_kmers"] / counts["assembly_kmers"]
                                    if counts["reliable_read_kmers"]
                                    and counts["assembly_kmers"] else None),
        "assembly_kmer_observed_fraction": (
            (counts["assembly_kmers"] - counts["assembly_kmers_absent"])
            / counts["assembly_kmers"] if counts["observed_read_kmers"]
            and counts["assembly_kmers"]
            and counts["assembly_kmers_absent"] is not None else None),
        "read_kmer_reliable_fraction": (
            counts["reliable_read_kmers"] / counts["observed_read_kmers"]
            if counts["observed_read_kmers"] else None),
    }


def _check_common(counts, values, n, strata, extra_integers=()):
    integers = [key for key in COUNTS_V2 if key not in strata]
    integers = [key for key in integers if key in counts]
    if not all(type(counts[key]) is int and counts[key] >= 0 for key in integers):
        raise ValueError("invalid k-mer support count")
    if extra_integers:
        if not all(type(counts[key]) is int and counts[key] >= 0
                   for key in extra_integers):
            raise ValueError("invalid k-mer support contig count")
    if (counts["distinct_molecules"] + counts["duplicate_pairs"] != n
            or counts["shared_kmers"] > min(counts["reliable_read_kmers"],
                                           counts["assembly_kmers"])
            or counts["reliable_read_kmers"] > counts["observed_read_kmers"]):
        raise ValueError("k-mer support count identity differs")


def _validate_v2_report(report):
    counts, values = report["counts"], report["values"]
    strata = ("assembly_kmers_absent", "assembly_kmers_low_depth",
              "assembly_kmers_reliable")
    n = counts["pairs"]
    _check_common(counts, values, n, strata)
    if n == 0:
        if (any(counts[key] is not None for key in strata)
                or counts["observed_read_kmers"] or counts["reliable_read_kmers"]
                or counts["shared_kmers"]):
            raise ValueError("no-read sample cannot classify k-mer support")
    elif (not all(type(counts[key]) is int and counts[key] >= 0 for key in strata)
          or counts["assembly_kmers_absent"] + counts["assembly_kmers_low_depth"]
          + counts["assembly_kmers_reliable"] != counts["assembly_kmers"]
          or counts["shared_kmers"] != counts["assembly_kmers_reliable"]):
        raise ValueError("k-mer support strata differ from assembly")
    if values != _expected_values(counts):
        raise ValueError("k-mer support value differs from counts")


def _validate_v3_report(report):
    counts, values = report["counts"], report["values"]
    strata = ("assembly_kmers_absent", "assembly_kmers_low_depth",
              "assembly_kmers_reliable")
    n = counts["pairs"]
    _check_common(counts, values, n, strata,
                  extra_integers=("assembly_contigs", "assembly_short_contigs"))
    contigs, short = counts["assembly_contigs"], counts["assembly_short_contigs"]
    if not (0 <= short <= contigs):
        raise ValueError("k-mer support short contigs differ from contigs")
    if contigs == 0 and (counts["assembly_kmers"] or counts["assembly_ambiguous_windows"]):
        raise ValueError("k-mer support contigs differ from words")
    if short == contigs and contigs > 0 and (
            counts["assembly_kmers"] or counts["assembly_ambiguous_windows"]):
        raise ValueError("k-mer support short-only assembly has words")
    usable = bool(counts["observed_read_kmers"])
    if n == 0 or not usable:
        if (any(counts[key] is not None for key in strata)
                or counts["reliable_read_kmers"]
                or counts["shared_kmers"]):
            raise ValueError("unusable read sample cannot classify k-mer support")
        if usable:
            raise ValueError("usable words require a sampled pair")
        if n and (counts["observed_read_kmers"] or counts["read_rejected_windows"] < 0):
            raise ValueError("invalid unusable read counts")
    else:
        if (not all(type(counts[key]) is int and counts[key] >= 0 for key in strata)
                or counts["assembly_kmers_absent"] + counts["assembly_kmers_low_depth"]
                + counts["assembly_kmers_reliable"] != counts["assembly_kmers"]
                or counts["shared_kmers"] != counts["assembly_kmers_reliable"]):
            raise ValueError("k-mer support strata differ from assembly")
    if n == 0 and counts["observed_read_kmers"]:
        raise ValueError("no-read sample cannot observe read words")
    if values != _expected_values(counts):
        raise ValueError("k-mer support value differs from counts")


def validate(report):
    """Check schema, exact count identities and documented missingness.

    Accepts retained v2 reports byte-for-byte and current v3 reports.  A v2
    report carries the superseded all-absent strata when pairs exist but no
    read word is usable; a v3 report carries unavailable strata there and
    the distinct-contig counts that keep short assemblies visible.
    """
    base = {"schema", "policy", "qualification_claim", "config",
            "status", "counts", "values"}
    if (not isinstance(report, dict) or report.get("qualification_claim") is not False
            or set(report) not in (base, base | {"sampling"})
            or set(report.get("values", {})) != set(VALUES)):
        raise ValueError("invalid k-mer support report")
    schema, policy = report.get("schema"), report.get("policy")
    if schema == V2_SCHEMA and policy == V2_POLICY:
        if set(report["counts"]) != set(COUNTS_V2):
            raise ValueError("invalid k-mer support report")
    elif schema == SCHEMA and policy == POLICY:
        if set(report["counts"]) != set(COUNTS):
            raise ValueError("invalid k-mer support report")
    else:
        raise ValueError("invalid k-mer support report")
    if not isinstance(report["config"], dict):
        raise ValueError("invalid k-mer support configuration")
    try:
        config = Config(**report["config"])
    except (TypeError, ValueError) as error:
        raise ValueError("invalid k-mer support configuration") from error
    if report["config"] != asdict(config):
        raise ValueError("k-mer support configuration is not canonical")
    if "sampling" in report:
        sampling = report["sampling"]
        if (not isinstance(sampling, dict)
                or set(sampling) != {"method", "original_pair_count"}
                or sampling["method"] != "bottom-k"
                or type(sampling["original_pair_count"]) is not int
                or sampling["original_pair_count"] < 0):
            raise ValueError("invalid k-mer support sampling record")
    counts, values = report["counts"], report["values"]
    n = counts.get("pairs")
    if type(n) is not int or n < 0:
        raise ValueError("invalid k-mer support count")
    if schema == V2_SCHEMA:
        _validate_v2_report(report)
    else:
        _validate_v3_report(report)
    if report["status"] != ("measured" if n else "no_reads"):
        raise ValueError("k-mer support status differs from denominator")
    for key, value in values.items():
        if value is not None and (type(value) not in (float, int)
                                 or not math.isfinite(value) or not 0 <= value <= 1):
            raise ValueError("invalid k-mer support fraction")
    if n == 0 and any(value is not None for value in values.values()):
        raise ValueError("no-read sample cannot define a fraction")
    if n > 0 and not counts["observed_read_kmers"] and any(
            value is not None for value in values.values()):
        raise ValueError("unusable read sample cannot define a fraction")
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
