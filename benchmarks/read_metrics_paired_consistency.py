"""Rigorous joint paired-read consistency diagnostics; experimental v2, not a gate.

The v1 public paired-read consistency scalar is the seed-tolerant share of
pairs with any placement.  It cannot separate an absent mate from a wrong
orientation or an impossible insert length, and it collapses every
multiplicity above one into a single ambiguity bit.  This module keeps the
same shared original-pair sample and the same exact inward-placement
relation as the frozen v1 oracle but exposes the structure the scalar hides:

* exact joint inward placement of both mates on one sequence, same strand,
  fragment length inside the configured insert bounds, overlap allowed;
  every placement is counted, never a single best mapping;
* explicit placement-multiplicity buckets, so ambiguity is a distribution;
* reason classes for unplaced pairs: one mate only, mates never on a common
  sequence, same-strand orientation only, insert incompatible, no mate;
* a mate-concordance fraction separating missing reconstruction (mates not
  present) from wrong orientation or insert length.

Every definition is a set or count, not a fitted heuristic.  Exact matching
is a conservative lower bound: a pair with sequencing errors can be absent
from the exact relation even when its molecule is correct.  The tolerant v1
seeded diagnostic remains the error-tolerant view.  Read-only placement does
not establish phase, a unique molecule or a haplotype.
"""
from bisect import bisect_left, bisect_right
from collections import Counter
from dataclasses import asdict
import hashlib
import json

from benchmarks.read_metrics_oracle import (
    AMBIGUOUS, Config, DNA, bounded_fasta, canonical, occurrences,
    original_pair_sample, rc, trim_adapter,
)

SCHEMA = "read-metrics-paired-consistency-v2"
POLICY = "read-metrics-paired-consistency-v2"
VALUES = (
    "joint_placement_fraction",
    "unique_placement_fraction",
    "ambiguous_placement_fraction",
    "mate_concordant_fraction",
)
COUNT_FIELDS = (
    "pairs",
    "distinct_molecules",
    "duplicate_pairs",
    "adapter_trimmed_mates",
    "ambiguous_pair_bases",
    "placed_pairs",
    "unique_pairs",
    "ambiguous_pairs",
    "placements_1",
    "placements_2",
    "placements_3_4",
    "placements_5_8",
    "placements_9_plus",
    "one_mate_pairs",
    "different_sequence_pairs",
    "same_strand_only_pairs",
    "insert_incompatible_pairs",
    "no_mate_pairs",
    "mate_concordant_pairs",
)
# Multiplicity is counted exactly only up to this cap; the top bucket is a
# documented lower bound, never a fabricated exact total.
MAX_COUNTED_PLACEMENTS = 9
# Occurrence scans are charged against this budget; exhaustion refuses the
# evaluation instead of truncating or guessing.  Three scans per oriented
# sequence per pair bound assembly length x sampled pairs at roughly
# 16.7 million; at the default 1,000-pair sample that is about 16.7 kb of
# distinct assembly sequence.  HIV-sized consensus sets fit; larger ones are
# refused explicitly rather than silently truncated.
MAX_OCCURRENCE_CHECKS = 100_000_000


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


def _assembly_sequences(contigs, cfg):
    """Distinct canonical ACGT sequences, exact RC duplicates collapsed.

    Placements are counted on these canonical representatives only: every
    physical inward fragment has exactly one representation with the left
    mate forward, so counting both strands would double every placement.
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
    unique = sorted(sequences)
    return sorted(set(unique) | {rc(seq) for seq in unique})


def _bucket(count):
    if count == 1:
        return "placements_1"
    if count == 2:
        return "placements_2"
    if count <= 4:
        return "placements_3_4"
    if count <= 8:
        return "placements_5_8"
    return "placements_9_plus"


def _pair_stats(oriented, left, right, cfg, budget):
    """Count inward joint placements and classify the pair's evidence.

    A placement is a left-mate start and a reverse-complemented right-mate
    start on the same oriented sequence with fragment length inside
    ``[insert_min, insert_max]``; overlap is allowed exactly as in v1.
    Every physical fragment has exactly one strand representation with the
    left mate forward, so counting these representations over both strands
    counts every mapping once.  ``concordant`` means some sequence carries
    both mates in an inward-compatible orientation ignoring insert length;
    ``same_strand`` means some sequence carries both mates in the same
    orientation.  Counting saturates at the bucket cap; the scan continues
    only to finish the classification flags.
    """
    count = 0
    left_any = right_any = concordant = same_strand = False
    right_rc = rc(right)
    for seq in oriented:
        budget[0] -= len(seq) * 3
        if budget[0] < 0:
            raise ValueError("paired consistency occurrence budget exceeded")
        starts = list(occurrences(seq, left))
        ends = list(occurrences(seq, right))
        inward_ends = list(occurrences(seq, right_rc))
        left_any = left_any or bool(starts)
        right_any = right_any or bool(ends)
        if starts and inward_ends:
            concordant = True
            if count < MAX_COUNTED_PLACEMENTS:
                for start in starts:
                    lo = max(start, start + len(left) - len(right),
                             start + cfg.insert_min - len(right))
                    hi = start + cfg.insert_max - len(right)
                    count = min(MAX_COUNTED_PLACEMENTS,
                                count + max(0, bisect_right(inward_ends, hi)
                                            - bisect_left(inward_ends, lo)))
                    if count >= MAX_COUNTED_PLACEMENTS:
                        break
        if starts and ends:
            same_strand = True
        if count >= MAX_COUNTED_PLACEMENTS and same_strand:
            break
    return count, left_any, right_any, concordant, same_strand


def evaluate(contigs, pairs, cfg=Config()):
    """Score one assembly against a shared original-pair sample.

    The denominator of every fraction is the number of distinct original
    molecules: exact duplicate trimmed pairs (both mates, qualities
    included) count once, and unmapped or unplaceable pairs stay in the
    denominator.  Missing is never zero: with no sampled pairs every value
    is unavailable.  An empty assembly yields real zeros, not missing.
    """
    oriented = _assembly_sequences(contigs, cfg)
    counts = Counter()
    molecules = set()
    budget = [MAX_OCCURRENCE_CHECKS]
    for left, right in pairs:
        if counts["pairs"] >= cfg.max_pairs:
            raise ValueError("pair budget exceeded: explicitly sample upstream")
        _validate_read(*left)
        _validate_read(*right)
        counts["pairs"] += 1
        ltrim = trim_adapter(left, cfg.adapter_trim_min)
        rtrim = trim_adapter(right, cfg.adapter_trim_min)
        counts["adapter_trimmed_mates"] += (ltrim != left) + (rtrim != right)
        identity = _molecule_identity(ltrim, rtrim)
        if identity in molecules:
            counts["duplicate_pairs"] += 1
            continue
        molecules.add(identity)
        counts["distinct_molecules"] += 1
        a, b = ltrim[0], rtrim[0]
        if not set(a) <= DNA or not set(b) <= DNA:
            counts["ambiguous_pair_bases"] += 1
            continue
        placed, left_any, right_any, concordant, same_strand = _pair_stats(
            oriented, a, b, cfg, budget)
        if placed:
            counts["placed_pairs"] += 1
            counts["unique_pairs"] += placed == 1
            counts["ambiguous_pairs"] += placed > 1
            counts[_bucket(placed)] += 1
        elif not left_any and not right_any:
            counts["no_mate_pairs"] += 1
        elif not left_any or not right_any:
            counts["one_mate_pairs"] += 1
        elif not concordant and not same_strand:
            counts["different_sequence_pairs"] += 1
        elif same_strand and not concordant:
            counts["same_strand_only_pairs"] += 1
        else:
            counts["insert_incompatible_pairs"] += 1
        counts["mate_concordant_pairs"] += concordant or same_strand
    denominator = counts["distinct_molecules"]
    values = dict.fromkeys(VALUES)
    if denominator:
        values = {
            "joint_placement_fraction": counts["placed_pairs"] / denominator,
            "unique_placement_fraction": counts["unique_pairs"] / denominator,
            "ambiguous_placement_fraction": counts["ambiguous_pairs"] / denominator,
            "mate_concordant_fraction": counts["mate_concordant_pairs"] / denominator,
        }
    return {
        "schema": SCHEMA,
        "policy": POLICY,
        "qualification_claim": False,
        "config": asdict(cfg),
        "status": "measured" if counts["pairs"] else "no_reads",
        "counts": {key: counts[key] for key in COUNT_FIELDS},
        "values": values,
    }


def validate(report):
    """Check schema, count identities and documented missingness."""
    base = {"schema", "policy", "qualification_claim", "config",
            "status", "counts", "values"}
    if (not isinstance(report, dict) or report.get("schema") != SCHEMA
            or report.get("policy") != POLICY
            or report.get("qualification_claim") is not False
            or set(report) not in (base, base | {"sampling"})
            or not isinstance(report.get("counts"), dict)
            or set(report["counts"]) != set(COUNT_FIELDS)
            or not isinstance(report.get("values"), dict)
            or set(report["values"]) != set(VALUES)):
        raise ValueError("invalid paired consistency report")
    try:
        config = Config(**report["config"])
    except (TypeError, ValueError) as error:
        raise ValueError("invalid paired consistency configuration") from error
    if report["config"] != asdict(config):
        raise ValueError("paired consistency configuration is not canonical")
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
            raise ValueError("invalid paired consistency sampling record")
    counts, values = report["counts"], report["values"]
    if not all(type(counts[key]) is int and counts[key] >= 0 for key in COUNT_FIELDS):
        raise ValueError("invalid paired consistency count")
    n = counts["pairs"]
    if counts["distinct_molecules"] + counts["duplicate_pairs"] != n:
        raise ValueError("pair molecule identity differs")
    if counts["adapter_trimmed_mates"] > 2 * n:
        raise ValueError("adapter trim count exceeds sampled mates")
    if counts["placed_pairs"] != counts["unique_pairs"] + counts["ambiguous_pairs"]:
        raise ValueError("placed pair identity differs")
    if counts["placed_pairs"] != sum(counts[key] for key in (
            "placements_1", "placements_2", "placements_3_4",
            "placements_5_8", "placements_9_plus")):
        raise ValueError("placement bucket identity differs")
    if counts["unique_pairs"] != counts["placements_1"]:
        raise ValueError("unique placement identity differs")
    if counts["ambiguous_pairs"] != sum(counts[key] for key in (
            "placements_2", "placements_3_4", "placements_5_8",
            "placements_9_plus")):
        raise ValueError("ambiguous placement identity differs")
    unplaced = (counts["one_mate_pairs"] + counts["different_sequence_pairs"]
                + counts["same_strand_only_pairs"]
                + counts["insert_incompatible_pairs"] + counts["no_mate_pairs"])
    if (counts["ambiguous_pair_bases"] + counts["placed_pairs"] + unplaced
            != counts["distinct_molecules"]):
        raise ValueError("pair classification identity differs")
    if not (counts["placed_pairs"] <= counts["mate_concordant_pairs"]
            <= counts["distinct_molecules"] - counts["ambiguous_pair_bases"]):
        raise ValueError("mate concordance identity differs")
    if report["status"] != ("measured" if n else "no_reads"):
        raise ValueError("paired consistency status differs from denominator")
    denominator = counts["distinct_molecules"]
    expected = dict.fromkeys(VALUES)
    if denominator:
        expected = {
            "joint_placement_fraction": counts["placed_pairs"] / denominator,
            "unique_placement_fraction": counts["unique_pairs"] / denominator,
            "ambiguous_placement_fraction": counts["ambiguous_pairs"] / denominator,
            "mate_concordant_fraction": counts["mate_concordant_pairs"] / denominator,
        }
    if values != expected:
        raise ValueError("paired consistency value differs from counts")
    for key, value in values.items():
        if value is None:
            continue
        if type(value) not in (float, int) or not 0 <= value <= 1:
            raise ValueError("invalid paired consistency fraction")
    if n == 0 and any(value is not None for value in values.values()):
        raise ValueError("no-read sample cannot define paired consistency")
    return report


def main():
    import argparse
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
