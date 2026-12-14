"""Shared construction bounds for the paired version 3 representation count.

Version 3 identifies a physical placement by its canonical assembly sequence
and fragment interval on the canonical strand.  ``placement_representations``
counts the strand representations visited while building that identity: for
each placement, at most one tuple per oriented sequence, hence at most two
representations (one per strand).  Counting stops once
``MAX_COUNTED_PLACEMENTS`` distinct placements exist, so one molecule can
contribute at most twice that cap.  Below the cap every placement contributes
at least one representation.

The version 3 evaluator is pinned by its proof family's science digest, so its
own validator cannot be tightened for retained proofs without a versioned
science revision.  The publication projection and the stage-policy snapshot
therefore re-check these construction bounds here, exactly as they already
share the version 2/version 3 refinement relation.  A genuine report always
satisfies them; rejecting an impossible one changes no value, schema, proof or
qualification policy.

This module produces no metric value.  It is validation only, so it is not
part of an evaluator's pinned science identity.
"""
from benchmarks.read_metrics_paired_consistency_v3 import MAX_COUNTED_PLACEMENTS

# (bucket, smallest physical placement count, largest physical placement
# count) for the buckets the evaluator reports.  The top bucket is open-ended
# but counting stops at the cap.
_BUCKETS = (
    ("placements_1", 1, 1),
    ("placements_2", 2, 2),
    ("placements_3_4", 3, 4),
    ("placements_5_8", 5, 8),
    ("placements_9_plus", MAX_COUNTED_PLACEMENTS, None),
)


def representation_violations(counts):
    """Return impossible representation counts; empty for a genuine report.

    ``counts`` is a validated version 3 paired-consistency count mapping.
    Version 2 reports predate the count and carry no key, so they are
    deliberately ignored.  Each violation is a short human-readable string;
    callers decide whether to raise.
    """
    if "placement_representations" not in counts:
        return ()
    representations = counts["placement_representations"]
    lower = upper = 0
    for bucket, least, most in _BUCKETS:
        number = counts[bucket]
        lower += least * number
        upper += 2 * (most if most is not None
                      else MAX_COUNTED_PLACEMENTS) * number
    problems = []
    if representations < lower:
        problems.append(
            f"placement representations {representations} below the "
            f"construction minimum {lower}")
    if representations > upper:
        problems.append(
            f"placement representations {representations} above the "
            f"construction maximum {upper}")
    return tuple(problems)
