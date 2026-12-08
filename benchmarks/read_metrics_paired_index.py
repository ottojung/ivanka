"""Experimental exact shared occurrence index for paired consistency.

The original evaluator remains unchanged. This implementation computes
the identical saturated placement multiplicity and flags, with a separate
explicit budget for index construction, retained positions and pair work.
No approximation, sampling change, or implicit increased scalar scan limit.
"""
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from dataclasses import asdict

from benchmarks import read_metrics_paired_consistency as scalar
from benchmarks.read_metrics_oracle import Config, DNA, rc, trim_adapter

PREFIX = 16
MAX_WORK = 100_000_000
MAX_POSITIONS = 1_000_000


class BudgetExceeded(ValueError):
    """The indexed evaluator could not finish within its work bound."""


class Budget:
    def __init__(self):
        self.remaining = MAX_WORK
        self.positions = 0

    def charge(self, amount):
        self.remaining -= amount
        if self.remaining < 0:
            raise BudgetExceeded("paired index work budget exceeded")

    def position(self):
        self.positions += 1
        if self.positions > MAX_POSITIONS:
            raise BudgetExceeded("paired index retained-position budget exceeded")


def occurrence_index(oriented, patterns, budget):
    """Retain sorted exact positions only for requested nonempty patterns.

    Every full match has its indexed prefix at the same position. Verify the
    entire pattern, including for repetitive prefixes and short reads.
    """
    by_width = defaultdict(lambda: defaultdict(list))
    for pattern in sorted(set(patterns)):
        if not pattern or not set(pattern) <= DNA:
            raise ValueError("invalid exact occurrence pattern")
        width = min(PREFIX, len(pattern))
        budget.charge(len(pattern))
        by_width[width][pattern[:width]].append(pattern)
    index = {}
    for sid, sequence in enumerate(oriented):
        for width, prefixes in sorted(by_width.items()):
            n = max(0, len(sequence) - width + 1)
            budget.charge(n * width)
            for start in range(n):
                for pattern in prefixes.get(sequence[start:start+width], ()):
                    budget.charge(len(pattern))
                    if sequence.startswith(pattern, start):
                        budget.position()
                        index.setdefault(pattern, {}).setdefault(sid, []).append(start)
    return index


def pair_stats(index, left, right, cfg, budget):
    starts_by_seq = index.get(left, {})
    ends_by_seq = index.get(right, {})
    inward_by_seq = index.get(rc(right), {})
    # The original early break only occurs once the top multiplicity bucket
    # and both orientation flags are already attained. At that point both
    # presence flags are also true. Global flags are therefore equivalent.
    budget.charge(len(starts_by_seq) + len(ends_by_seq) + len(inward_by_seq))
    concordant = bool(starts_by_seq.keys() & inward_by_seq.keys())
    same_strand = bool(starts_by_seq.keys() & ends_by_seq.keys())
    count = 0
    for sid in sorted(starts_by_seq.keys() & inward_by_seq.keys()):
        ends = inward_by_seq[sid]
        for start in starts_by_seq[sid]:
            budget.charge(2 * (len(ends).bit_length() + 1))
            lo = max(start, start + len(left) - len(right),
                     start + cfg.insert_min - len(right))
            hi = start + cfg.insert_max - len(right)
            count = min(scalar.MAX_COUNTED_PLACEMENTS, count + max(
                0, bisect_right(ends, hi) - bisect_left(ends, lo)))
            if count >= scalar.MAX_COUNTED_PLACEMENTS:
                return count, True, bool(ends_by_seq), concordant, same_strand
    return count, bool(starts_by_seq), bool(ends_by_seq), concordant, same_strand


def evaluate(contigs, pairs, cfg=Config()):
    oriented = scalar._assembly_sequences(contigs, cfg)
    budget = Budget()
    counts = Counter()
    molecules = set()
    qualified = []
    patterns = set()
    for left, right in pairs:
        if counts["pairs"] >= cfg.max_pairs:
            raise ValueError("pair budget exceeded: explicitly sample upstream")
        scalar._validate_read(*left)
        scalar._validate_read(*right)
        budget.charge(len(left[0]) + len(right[0]))
        counts["pairs"] += 1
        ltrim = trim_adapter(left, cfg.adapter_trim_min)
        rtrim = trim_adapter(right, cfg.adapter_trim_min)
        counts["adapter_trimmed_mates"] += (ltrim != left) + (rtrim != right)
        identity = scalar._molecule_identity(ltrim, rtrim)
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
    index = occurrence_index(oriented, patterns, budget)
    for a, b in qualified:
        placed, left_any, right_any, concordant, same_strand = pair_stats(
            index, a, b, cfg, budget)
        if placed:
            counts["placed_pairs"] += 1
            counts["unique_pairs"] += placed == 1
            counts["ambiguous_pairs"] += placed > 1
            counts[scalar._bucket(placed)] += 1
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
    values = dict.fromkeys(scalar.VALUES)
    if n:
        values = {
            "joint_placement_fraction": counts["placed_pairs"] / n,
            "unique_placement_fraction": counts["unique_pairs"] / n,
            "ambiguous_placement_fraction": counts["ambiguous_pairs"] / n,
            "mate_concordant_fraction": counts["mate_concordant_pairs"] / n,
        }
    result = {"schema": scalar.SCHEMA, "policy": scalar.POLICY,
              "qualification_claim": False, "config": asdict(cfg),
              "status": "measured" if counts["pairs"] else "no_reads",
              "counts": {key: counts[key] for key in scalar.COUNT_FIELDS},
              "values": values}
    scalar.validate(result)
    return result
