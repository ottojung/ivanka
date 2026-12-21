"""Reporting-only attribution of uncovered sample violations.

The uncovered metric scores the final MAX MiCall alignment at minimum coverage
1; the covered diagnostic scores the same alignment at minimum coverage 100.
Their difference is the depth 1-99 extension.  An uncovered violation can be

* caused by a rival's extension (the rival gains bases at depth 1-99 that the
  candidate does not have), or
* robust to depth (the violation remains when every party is capped at its
  depth >= 100 score), or
* masked by the candidate's own extension (the candidate gains bases at depth
  1-99, so a violation that exists at depth 100 disappears at depth 1).

This module never decides a gate and never re-implements a threshold: the
caller passes its own ``is_violation(candidate, rivals)`` predicate (for
example one built on ``benchmarks.expanded.gate_metrics.sample_bounds``).
It performs no assembly and uses no reference.
"""

ATTRIBUTIONS = ("not-a-violation", "rival-extension", "depth-robust")


def _cap(value, covered):
    """Depth-100 cap: remove depth 1-99 extension, never add bases."""
    return min(value, covered)


def attribute(*, candidate_uncovered, candidate_covered, rivals_uncovered,
              rivals_covered, is_violation):
    """Attribute one measured uncovered violation.

    ``rivals_uncovered`` / ``rivals_covered`` map a tool name to its score on
    each axis.  Only tools present on both axes take part in the capped
    evaluations; the uncapped evaluation uses the full uncovered mapping, so it
    is exactly the measurement that was made.
    """
    paired = {t: (rivals_uncovered[t], rivals_covered[t])
              for t in rivals_uncovered if t in rivals_covered}
    capped = {t: _cap(u, c) for t, (u, c) in paired.items()}
    cand_capped = _cap(candidate_uncovered, candidate_covered)

    base = is_violation(candidate_uncovered, dict(rivals_uncovered))
    covered = is_violation(candidate_covered, dict(rivals_covered))
    rival_capped = is_violation(candidate_uncovered, capped)
    both_capped = is_violation(cand_capped, capped)

    if not base:
        label = "not-a-violation"
    elif both_capped:
        label = "depth-robust"
    else:
        label = "rival-extension"

    return {
        "attribution": label,
        "violation_uncovered": base,
        "violation_covered": covered,
        "violation_with_rivals_capped": rival_capped,
        "violation_with_both_capped": both_capped,
        "rival_extension_cause": base and not rival_capped,
        "depth_robust": base and both_capped,
        "candidate_extension": candidate_uncovered - candidate_covered,
        "masked_by_candidate_extension": (not base and covered
                                          and candidate_uncovered > candidate_covered),
        "rival_extensions": {t: u - c for t, (u, c) in paired.items() if u != c},
        "arms_paired": len(paired),
    }


def tie_band(candidate, best, worst, band=0.01):
    """Relative margins of a candidate to the two sample thresholds.

    Reporting only.  A positive margin means the threshold fires.  ``binding``
    is the smallest positive margin (``None`` when nothing fires) and
    ``inside_band`` says whether it is closer than ``band`` (default 1 %).
    """
    margins = {}
    if best:
        margins["below_90pct_best"] = (9.0 * best - 10.0 * candidate) / (9.0 * best)
    if worst:
        margins["below_worst"] = (worst - candidate) / worst
    positive = [m for m in margins.values() if m > 0]
    binding = min(positive) if positive else None
    return {
        "margins": margins,
        "binding": binding,
        "inside_band": binding is not None and binding < band,
    }
