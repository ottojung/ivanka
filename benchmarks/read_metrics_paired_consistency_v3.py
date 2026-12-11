"""Explicit version 3 paired-read consistency revision; experimental, not a gate.

Version 2 counts left-forward joint placements over both strand
representations of every distinct assembly sequence.  Its documentation
claims that this counts every physical fragment once, but the claim fails
when both strand representations match: a fragment can be enumerated on a
sequence and again on its reverse complement even though it is one physical
placement.  Version 3 identifies a physical placement by

    (canonical assembly sequence, fragment interval on the canonical strand)

and counts it once.  Legitimate ambiguity stays ambiguous: the same pair
matching two distinct loci still has two placements, and the joint-placement
and mate-concordant fractions are unchanged because they only ask whether a
pair is placed or concordant at all.

Version 2 is retained science.  Its module, constants and report bytes are
unchanged; this module imports its frozen helpers and validates version 2
reports through them.  Version 3 is selected explicitly by schema and policy
(``read-metrics-paired-consistency-v3``), and carries the additional
``placement_representations`` count so a relabelled version 2 report fails
closed.  No qualification gate, threshold, composite, MiCall artifact,
stage, lease, grant or cohort changes.
"""
import argparse
from bisect import bisect_left, bisect_right
from collections import Counter
from dataclasses import asdict
import json

from benchmarks import read_metrics_paired_consistency as v2
from benchmarks.read_metrics_oracle import (
    Config, DNA, bounded_fasta, canonical, occurrences, original_pair_sample,
    rc, trim_adapter,
)

SCHEMA = "read-metrics-paired-consistency-v3"
POLICY = "read-metrics-paired-consistency-v3"
VALUES = v2.VALUES
COUNT_FIELDS = v2.COUNT_FIELDS + ("placement_representations",)
MAX_COUNTED_PLACEMENTS = v2.MAX_COUNTED_PLACEMENTS
MAX_OCCURRENCE_CHECKS = v2.MAX_OCCURRENCE_CHECKS
PLACEMENT_BUCKETS = (
    "placements_1",
    "placements_2",
    "placements_3_4",
    "placements_5_8",
    "placements_9_plus",
)


def _placement_key(seq, start, stop):
    """Canonical identity of one physical placement on a double-stranded sequence.

    ``seq`` and its reverse complement describe the same physical molecule.
    The fragment interval ``[start, stop)`` on ``seq`` is the same physical
    placement as ``[len(seq) - stop, len(seq) - start)`` on the reverse
    complement.  The interval is therefore expressed in coordinates of the
    canonical strand: kept when ``seq`` already is the canonical
    representative and mirrored otherwise.  Choosing the smaller interval
    blindly would merge two distinct loci that happen to be mirror images of
    each other.  Two placements share a key exactly when they are the same
    locus seen from opposite strands; distinct loci keep distinct keys.
    """
    representative = canonical(seq)
    if seq != representative:
        start, stop = len(seq) - stop, len(seq) - start
    return representative, (start, stop)


def _pair_stats(oriented, left, right, cfg, budget):
    """Count distinct physical placements and their strand representations.

    A placement is a left-mate start and a reverse-complemented right-mate
    start on the same oriented sequence with fragment length inside
    ``[insert_min, insert_max]``; overlap is allowed exactly as in v1/v2.
    Every representation is canonicalized by :func:`_placement_key`, so one
    physical fragment on both strands contributes once.  Counting stops at
    the documented bucket cap: when the distinct count reaches the cap the
    bucket is a lower bound.  ``representations`` is exact whenever the cap is
    not reached, because every representation of every sequence was visited.

    ``concordant`` means some sequence carries both mates inward-compatible
    ignoring insert length; ``same_strand`` means some sequence carries both
    mates in the same orientation.
    """
    keys = set()
    representations = 0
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
            if len(keys) < MAX_COUNTED_PLACEMENTS:
                for start in starts:
                    lo = max(start, start + len(left) - len(right),
                             start + cfg.insert_min - len(right))
                    hi = start + cfg.insert_max - len(right)
                    for end in inward_ends[bisect_left(inward_ends, lo):
                                           bisect_right(inward_ends, hi)]:
                        representations += 1
                        keys.add(_placement_key(seq, start, end + len(right)))
                        if len(keys) >= MAX_COUNTED_PLACEMENTS:
                            break
                    if len(keys) >= MAX_COUNTED_PLACEMENTS:
                        break
        if starts and ends:
            same_strand = True
        if len(keys) >= MAX_COUNTED_PLACEMENTS and same_strand:
            break
    return (len(keys), representations, left_any, right_any,
            concordant, same_strand)


def evaluate(contigs, pairs, cfg=Config()):
    """Score one assembly against a shared original-pair sample.

    The denominator of every fraction is the number of distinct original
    molecules, exactly as in version 2: exact duplicate trimmed pairs count
    once, and unmapped or unplaceable pairs stay in it.  Missing is never
    zero: with no sampled pairs every value is unavailable, while an empty
    assembly yields real zeros.
    """
    oriented = v2._assembly_sequences(contigs, cfg)
    counts = Counter()
    molecules = set()
    budget = [MAX_OCCURRENCE_CHECKS]
    for left, right in pairs:
        if counts["pairs"] >= cfg.max_pairs:
            raise ValueError("pair budget exceeded: explicitly sample upstream")
        v2._validate_read(*left)
        v2._validate_read(*right)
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
        placed, representations, left_any, right_any, concordant, same_strand = (
            _pair_stats(oriented, a, b, cfg, budget))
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
    """Check a v3 report, or a retained v2 report under its own schema.

    A v3 report must carry the physical-placement counts and the extra
    ``placement_representations`` count.  A v2 report is delegated unchanged
    to the pinned version 2 validator.  Neither can be relabelled as the
    other, and no hybrid count set is accepted.
    """
    if (isinstance(report, dict)
            and (report.get("schema"), report.get("policy"))
            == (v2.SCHEMA, v2.POLICY)):
        return v2.validate(report)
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
        raise ValueError("invalid paired consistency v3 report")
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
                or report["counts"]["pairs"] != min(
                    config.max_pairs, sampling["original_pair_count"])):
            raise ValueError("invalid paired consistency sampling record")
    counts, values = report["counts"], report["values"]
    if not all(type(counts[key]) is int and counts[key] >= 0
               for key in COUNT_FIELDS):
        raise ValueError("invalid paired consistency count")
    n = counts["pairs"]
    if counts["distinct_molecules"] + counts["duplicate_pairs"] != n:
        raise ValueError("pair molecule identity differs")
    if counts["adapter_trimmed_mates"] > 2 * n:
        raise ValueError("adapter trim count exceeds sampled mates")
    if counts["placed_pairs"] != counts["unique_pairs"] + counts["ambiguous_pairs"]:
        raise ValueError("placed pair identity differs")
    buckets = sum(counts[key] for key in PLACEMENT_BUCKETS)
    if counts["placed_pairs"] != buckets:
        raise ValueError("placement bucket identity differs")
    if counts["unique_pairs"] != counts["placements_1"]:
        raise ValueError("unique placement identity differs")
    if counts["ambiguous_pairs"] != sum(counts[key] for key in PLACEMENT_BUCKETS[1:]):
        raise ValueError("ambiguous placement identity differs")
    # Each distinct placement has at least one strand representation.  The
    # difference is the number of mirrored duplicates collapsed, exact when
    # the bucket cap was not reached and a lower bound when it was.
    representations = counts["placement_representations"]
    if representations < buckets:
        raise ValueError("placement representation identity differs")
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
    for value in values.values():
        if value is None:
            continue
        if type(value) not in (float, int) or not 0 <= value <= 1:
            raise ValueError("invalid paired consistency fraction")
    if n == 0 and any(value is not None for value in values.values()):
        raise ValueError("no-read sample cannot define paired consistency")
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
