"""Bounded synthetic-only ground-truth calibration of the support metrics.

Known truth is used only to construct assembly controls, never passed as
evaluation metadata.  The rigorous support diagnostics are scored on the
generating sequences and on deterministic damages of them, so their ordering
can be checked against truth instead of only against hand-written fixtures.
No sequences, paths, read names or individual placements are printed.
"""
import argparse
from dataclasses import replace
import json
from pathlib import Path
import random

from benchmarks import read_metrics_continuity as continuity
from benchmarks import read_metrics_kmer_support as kmer
from benchmarks import read_metrics_paired_consistency as paired_v2
from benchmarks import read_metrics_paired_consistency_v3 as paired_v3
from benchmarks.read_metrics_oracle import (
    Config, bounded_fasta, original_pair_sample, rc,
)

FAMILIES = (
    ("kmer", kmer),
    ("continuity", continuity),
    ("paired_v2", paired_v2),
    ("paired_v3", paired_v3),
)
PAIRED_FAMILIES = ("paired_v2", "paired_v3")
LIMITATIONS = (
    "bounded deterministic sample; controls are homologous damages of the "
    "generating sequences, not independent assemblies; the metrics measure "
    "read support or likelihood, not base correctness; no composite score")

# Only aggregate key subsets are retained in the evidence.  Every retained
# value is already an aggregate over the sample.
COUNT_KEYS = {
    "kmer": ("pairs", "distinct_molecules", "duplicate_pairs",
             "observed_read_kmers", "reliable_read_kmers", "assembly_kmers",
             "shared_kmers", "assembly_kmers_absent",
             "assembly_kmers_low_depth", "assembly_kmers_reliable",
             "assembly_ambiguous_windows", "read_rejected_windows",
             "assembly_contigs", "assembly_short_contigs"),
    "continuity": ("pairs", "distinct_molecules", "duplicate_pairs",
                   "assembly_kmers", "supported_assembly_kmers",
                   "observed_read_kmers", "reliable_read_kmers",
                   "reliable_links", "credited_segments",
                   "distinct_segments", "variant_segments",
                   "unsupported_joins", "repeat_breaks", "runs",
                   "observed_junctions", "supported_junctions"),
    "paired_v2": ("pairs", "distinct_molecules", "duplicate_pairs",
                  "placed_pairs", "unique_pairs", "ambiguous_pairs",
                  "mate_concordant_pairs", "one_mate_pairs", "no_mate_pairs",
                  "different_sequence_pairs", "same_strand_only_pairs",
                  "insert_incompatible_pairs", "ambiguous_pair_bases"),
    "paired_v3": ("pairs", "distinct_molecules", "duplicate_pairs",
                  "placed_pairs", "unique_pairs", "ambiguous_pairs",
                  "mate_concordant_pairs", "one_mate_pairs", "no_mate_pairs",
                  "different_sequence_pairs", "same_strand_only_pairs",
                  "insert_incompatible_pairs", "ambiguous_pair_bases",
                  "placement_representations"),
}


def _substituted(rng, seq):
    if not seq:
        return seq
    chars = list(seq)
    for pos in rng.sample(range(len(seq)), max(1, len(seq) // 100)):
        chars[pos] = rng.choice(sorted(set("ACGT") - {chars[pos]}))
    return "".join(chars)


def _fragments(seq):
    """Two overlapping halves; the overlap stays at least k when possible."""
    if len(seq) < 2:
        return [seq]
    cut = len(seq) // 2
    overlap = min(200, cut)
    return [seq[:cut + overlap], seq[cut - overlap:]]


def _deletion(seq):
    drop = max(1, len(seq) // 10)
    return seq[:(len(seq) - drop) // 2] + seq[(len(seq) + drop) // 2:]


def controls(truth):
    """Named assembly controls derived only from the generating sequences."""
    rng = random.Random(271828)
    truth = list(truth)
    out = {
        "truth": truth,
        "reverse_complement": [rc(seq) for seq in truth],
        "duplicate_rc": truth + [rc(seq) for seq in truth],
        "fragmented": [part for seq in truth for part in _fragments(seq)],
        "deletion_10pct": [_deletion(seq) for seq in truth],
        "substitution_1pct": [_substituted(rng, seq) for seq in truth],
    }
    if len(truth) > 1:
        out["one_variant"] = truth[:1]
    return out


def measure(seqs, reads, cfg):
    """Aggregate values and selected counts for every support family."""
    out = {}
    for name, module in FAMILIES:
        report = module.evaluate(seqs, reads, cfg)
        module.validate(report)
        out[name] = {
            "status": report["status"],
            "values": report["values"],
            "counts": {key: report["counts"][key] for key in COUNT_KEYS[name]},
        }
    return out


def _equal(left, right):
    """True/False only when both sides are present; None marks unavailable."""
    if left is None or right is None:
        return None
    return left == right


def _all(results):
    """False dominates, then unavailable, then True."""
    if any(result is False for result in results):
        return False
    if any(result is None for result in results):
        return None
    return True


def _same_mapping(left, right):
    return _all([_equal(left[key], right[key]) for key in left])


def _at_most(left, right):
    """True/False only when both are numbers; None marks unavailable."""
    if left is None or right is None:
        return None
    return left <= right


def _all_at_most(results):
    return _all(results)


def _paired_refinement(old, new):
    """The documented v3 refinement: denominators/classes equal, unique up,
    ambiguous down, joint and mate-concordant unchanged."""
    a, b = old["counts"], new["counts"]
    va, vb = old["values"], new["values"]
    checks = {
        "pairs_equal": a["pairs"] == b["pairs"],
        "molecules_equal": a["distinct_molecules"] == b["distinct_molecules"],
        "placed_equal": a["placed_pairs"] == b["placed_pairs"],
        "concordant_equal": a["mate_concordant_pairs"] == b["mate_concordant_pairs"],
        "joint_equal": _equal(va["joint_placement_fraction"],
                              vb["joint_placement_fraction"]),
        "mate_equal": _equal(va["mate_concordant_fraction"],
                             vb["mate_concordant_fraction"]),
        "unique_not_lower": _at_most(va["unique_placement_fraction"],
                                     vb["unique_placement_fraction"]),
        "ambiguous_not_higher": _at_most(vb["ambiguous_placement_fraction"],
                                        va["ambiguous_placement_fraction"]),
    }
    return checks


def _invariants(rows):
    """Truth-derived ordering checks; None means the value is unavailable."""
    truth = rows["truth"]
    checks = {}

    def same_family(control, family):
        return _same_mapping(truth[family]["values"],
                             rows[control][family]["values"])

    def exact_family(control, family):
        return _all([
            _equal(truth[family]["status"], rows[control][family]["status"]),
            same_family(control, family),
            _same_mapping(truth[family]["counts"],
                          rows[control][family]["counts"]),
        ])

    checks["reverse_complement_exact"] = _all([
        exact_family("reverse_complement", name) for name, _ in FAMILIES])
    checks["duplicate_rc_exact"] = _all([
        exact_family("duplicate_rc", name) for name, _ in FAMILIES])
    checks["fragmented_kmer_exact"] = same_family("fragmented", "kmer")
    checks["fragmented_continuity_not_longer"] = _at_most(
        rows["fragmented"]["continuity"]["values"]["longest_supported_segment_nt"],
        truth["continuity"]["values"]["longest_supported_segment_nt"])
    checks["fragmented_paired_not_higher"] = _all_at_most([
        _at_most(rows["fragmented"][name]["values"]["joint_placement_fraction"],
                 truth[name]["values"]["joint_placement_fraction"])
        for name in PAIRED_FAMILIES])
    checks["deletion_recall_not_higher"] = _at_most(
        rows["deletion_10pct"]["kmer"]["values"]["molecule_kmer_recall"],
        truth["kmer"]["values"]["molecule_kmer_recall"])
    checks["deletion_continuity_not_longer"] = _at_most(
        rows["deletion_10pct"]["continuity"]["values"]["nonredundant_supported_nt"],
        truth["continuity"]["values"]["nonredundant_supported_nt"])
    checks["deletion_paired_not_higher"] = _all_at_most([
        _at_most(rows["deletion_10pct"][name]["values"]["joint_placement_fraction"],
                 truth[name]["values"]["joint_placement_fraction"])
        for name in PAIRED_FAMILIES])
    checks["substitution_recall_not_higher"] = _at_most(
        rows["substitution_1pct"]["kmer"]["values"]["molecule_kmer_recall"],
        truth["kmer"]["values"]["molecule_kmer_recall"])
    checks["substitution_precision_not_higher"] = _at_most(
        rows["substitution_1pct"]["kmer"]["values"]["molecule_kmer_precision"],
        truth["kmer"]["values"]["molecule_kmer_precision"])
    checks["substitution_continuity_not_longer"] = _at_most(
        rows["substitution_1pct"]["continuity"]["values"]["longest_supported_segment_nt"],
        truth["continuity"]["values"]["longest_supported_segment_nt"])
    checks["substitution_paired_not_higher"] = _all_at_most([
        _at_most(rows["substitution_1pct"][name]["values"]["joint_placement_fraction"],
                 truth[name]["values"]["joint_placement_fraction"])
        for name in PAIRED_FAMILIES])
    if "one_variant" in rows:
        checks["one_variant_recall_not_higher"] = _at_most(
            rows["one_variant"]["kmer"]["values"]["molecule_kmer_recall"],
            truth["kmer"]["values"]["molecule_kmer_recall"])
        checks["one_variant_paired_not_higher"] = _all_at_most([
            _at_most(rows["one_variant"][name]["values"]["joint_placement_fraction"],
                     truth[name]["values"]["joint_placement_fraction"])
            for name in PAIRED_FAMILIES])
    for control in rows:
        checks[control + "_paired_refinement"] = _paired_refinement(
            rows[control]["paired_v2"], rows[control]["paired_v3"])
    return checks


def calibrate(case, cfg):
    reads, total = original_pair_sample(case / "reads/R1.fastq.gz",
                                        case / "reads/R2.fastq.gz",
                                        cfg.max_pairs)
    truth = list(bounded_fasta(case / "hidden-truth/haplotypes.fasta",
                               cfg.max_assembly_bases))
    rows = {name: measure(seqs, reads, cfg) for name, seqs in controls(truth).items()}
    return {
        "case": case.name,
        "sampled_pairs": len(reads),
        "original_pairs": total,
        "config": {key: getattr(cfg, key) for key in (
            "k", "min_q", "min_pairs", "insert_min", "insert_max",
            "max_pairs", "max_assembly_bases", "adapter_trim_min")},
        "controls": rows,
        "checks": _invariants(rows),
        "limitations": LIMITATIONS,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", type=Path, nargs="+")
    parser.add_argument("--max-pairs", type=int, default=200)
    args = parser.parse_args()
    cfg = replace(Config(), max_pairs=args.max_pairs)
    for case in args.case:
        print(json.dumps(calibrate(case, cfg), sort_keys=True, allow_nan=False),
              flush=True)


if __name__ == "__main__":
    main()
