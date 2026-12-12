"""Shared version 2/version 3 paired-consistency refinement validation.

Version 3 only collapses mirrored strand representations of one physical
placement.  It therefore must not change the sampled pairs, molecule
identity, ambiguity classification, joint placement, mate concordance or any
unplaced reason class, and it can only move a pair from ambiguous to unique.
The stage-policy snapshot readback and the publication projection both
enforce exactly this relation, so it lives here once instead of drifting
between the two boundaries.

This module produces no metric value.  It is validation only, so it is not
part of an evaluator's pinned science identity; the evaluators themselves
remain frozen in their own modules.
"""
from benchmarks import read_metrics_paired_consistency as v2

# Counts version 3 must preserve exactly.  Everything the two revisions
# classify identically belongs here.  The multiplicity buckets and the
# unique/ambiguous counts are the documented exception: collapsing mirrored
# representations can only move a pair from ambiguous to unique.
_VERSION_SPECIFIC_COUNTS = frozenset((
    "unique_pairs",
    "ambiguous_pairs",
    "placements_1",
    "placements_2",
    "placements_3_4",
    "placements_5_8",
    "placements_9_plus",
))
SHARED_COUNTS = tuple(
    key for key in v2.COUNT_FIELDS if key not in _VERSION_SPECIFIC_COUNTS)

# Values that must be identical: they ask whether a pair is placed or mate
# concordant at all, which a representation collapse cannot change.
SHARED_VALUES = ("joint_placement_fraction", "mate_concordant_fraction")


def refinement_violations(v2_report, v3_report):
    """Return documented refinement violations; empty when version 3 refines.

    Both arguments are reports or proof payloads carrying ``counts`` and
    ``values``.  Callers validate each revision first; this function checks
    only the relation between them and never repairs or infers a value.
    """
    old, new = v2_report["counts"], v3_report["counts"]
    problems = []
    for key in SHARED_COUNTS:
        if key not in old or key not in new:
            problems.append(f"{key} is missing")
        elif old[key] != new[key]:
            problems.append(f"{key} differs ({old[key]!r} != {new[key]!r})")
    for key, comparison in (("unique_pairs", "loses"), ("ambiguous_pairs", "adds")):
        if key not in old or key not in new:
            problems.append(f"{key} is missing")
        elif ((comparison == "loses" and new[key] < old[key])
              or (comparison == "adds" and new[key] > old[key])):
            problems.append(f"version 3 {comparison} {key}")
    for key in SHARED_VALUES:
        if (key not in v2_report["values"] or key not in v3_report["values"]
                or v2_report["values"][key] != v3_report["values"][key]):
            problems.append(f"{key} differs")
    return tuple(problems)
