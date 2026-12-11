"""Experimental exact shared occurrence index for paired consistency v3.

The version 2 indexed implementation remains unchanged under its own
proof-family digest. This module computes the identical saturated physical-
placement multiplicity, strand-representation count and classification flags
as ``read_metrics_paired_consistency_v3``, reusing the bounded occurrence
index and explicit construction, retained-position and pair-work budgets of
``read_metrics_paired_index``. No approximation, sampling change or implicit
increased scalar scan limit.
"""
from bisect import bisect_left, bisect_right
from collections import Counter
from dataclasses import asdict

from benchmarks import read_metrics_paired_consistency as v2
from benchmarks import read_metrics_paired_consistency_v3 as v3
from benchmarks import read_metrics_paired_index as index
from benchmarks.read_metrics_oracle import Config, DNA, rc, trim_adapter

BudgetExceeded = index.BudgetExceeded
Budget = index.Budget


def pair_stats(occurrences, oriented, left, right, cfg, budget):
    """Count distinct physical placements and their strand representations.

    Mirrors :func:`read_metrics_paired_consistency_v3._pair_stats` with sorted
    occurrence lists from the shared index instead of rescanning every
    sequence. A placement is identified by the canonical sequence and the
    fragment interval expressed on the canonical strand, so one physical
    fragment seen from both strands counts once. Counting saturates at the
    documented bucket cap; the representation count is exact below it.
    """
    starts_by_seq = occurrences.get(left, {})
    ends_by_seq = occurrences.get(right, {})
    inward_by_seq = occurrences.get(rc(right), {})
    budget.charge(len(starts_by_seq) + len(ends_by_seq) + len(inward_by_seq))
    concordant = bool(starts_by_seq.keys() & inward_by_seq.keys())
    same_strand = bool(starts_by_seq.keys() & ends_by_seq.keys())
    keys = set()
    representations = 0
    for sid in sorted(starts_by_seq.keys() & inward_by_seq.keys()):
        sequence = oriented[sid]
        ends = inward_by_seq[sid]
        for start in starts_by_seq[sid]:
            budget.charge(2 * (len(ends).bit_length() + 1))
            lo = max(start, start + len(left) - len(right),
                     start + cfg.insert_min - len(right))
            hi = start + cfg.insert_max - len(right)
            for end in ends[bisect_left(ends, lo):bisect_right(ends, hi)]:
                representations += 1
                keys.add(v3._placement_key(
                    sequence, start, end + len(right)))
                if len(keys) >= v2.MAX_COUNTED_PLACEMENTS:
                    return (len(keys), representations, bool(starts_by_seq),
                            bool(ends_by_seq), concordant, same_strand)
    return (len(keys), representations, bool(starts_by_seq),
            bool(ends_by_seq), concordant, same_strand)


def evaluate(contigs, pairs, cfg=Config()):
    """Score one assembly exactly as the version 3 scalar evaluator does."""
    oriented = v2._assembly_sequences(contigs, cfg)
    budget = Budget()
    counts = Counter()
    molecules = set()
    qualified = []
    patterns = set()
    for left, right in pairs:
        if counts["pairs"] >= cfg.max_pairs:
            raise ValueError("pair budget exceeded: explicitly sample upstream")
        v2._validate_read(*left)
        v2._validate_read(*right)
        budget.charge(len(left[0]) + len(right[0]))
        counts["pairs"] += 1
        ltrim = trim_adapter(left, cfg.adapter_trim_min)
        rtrim = trim_adapter(right, cfg.adapter_trim_min)
        counts["adapter_trimmed_mates"] += (ltrim != left) + (rtrim != right)
        identity = v2._molecule_identity(ltrim, rtrim)
        if identity in molecules:
            counts["duplicate_pairs"] += 1
            continue
        molecules.add(identity)
        counts["distinct_molecules"] += 1
        a, b = ltrim[0], rtrim[0]
        if not set(a) <= DNA or not set(b) <= DNA:
            counts["ambiguous_pair_bases"] += 1
            continue
        qualified.append((a, b))
        patterns.update((a, b, rc(b)))
    occurrences = index.occurrence_index(oriented, patterns, budget)
    for a, b in qualified:
        (placed, representations, left_any, right_any,
         concordant, same_strand) = pair_stats(
            occurrences, oriented, a, b, cfg, budget)
        counts["placement_representations"] += representations
        if placed:
            counts["placed_pairs"] += 1
            counts["unique_pairs"] += placed == 1
            counts["ambiguous_pairs"] += placed > 1
            counts[v2._bucket(placed)] += 1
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
    n = counts["distinct_molecules"]
    values = dict.fromkeys(v3.VALUES)
    if n:
        values = {
            "joint_placement_fraction": counts["placed_pairs"] / n,
            "unique_placement_fraction": counts["unique_pairs"] / n,
            "ambiguous_placement_fraction": counts["ambiguous_pairs"] / n,
            "mate_concordant_fraction": counts["mate_concordant_pairs"] / n,
        }
    result = {"schema": v3.SCHEMA, "policy": v3.POLICY,
              "qualification_claim": False, "config": asdict(cfg),
              "status": "measured" if counts["pairs"] else "no_reads",
              "counts": {key: counts[key] for key in v3.COUNT_FIELDS},
              "values": values}
    v3.validate(result)
    return result
