"""Per-seed low-coverage accounting without changing the pinned final reader.

`benchmarks.uncovered_consensus.low_coverage` reports only the aggregate of
unambiguous calls suppressed by MiCall's 100x threshold. That aggregate cannot
say which seed lost its calls, and it is not usable as a depth bound when one
seed's per-position depth table is missing. This module keeps the same writer
contract and monotonicity checks but exposes the per-seed counts:

- the covered and uncovered reports share seed selection, the MAX mixture
  cutoff and the deletion policy, and differ only in the depth threshold;
- an ACGT call survives unchanged or is trimmed/masked, so a call absent from
  the covered report was suppressed by the threshold;
- therefore a seed with zero retained calls has every call below 100x, and in
  general at most the retained count can be at or above 100x.

The accounting is a bound, not a depth measurement, and it cannot replace
independent provenance validation of the two reports.
"""
from benchmarks.uncovered_consensus import BASES


def _acgt(seq):
    return sum(c in BASES for c in seq)


def suppressed_by_seed(uncovered, covered):
    """Map each uncovered seed identity to its unambiguous call accounting."""
    u, c = uncovered["rows"], covered["rows"]
    if set(c) - set(u):
        raise ValueError("covered seed absent from uncovered final")
    counts = {}
    for ident, (_, seq) in u.items():
        old = c.get(ident, (0, ""))[1]
        if any(old.count(base) > seq.count(base) for base in BASES):
            raise ValueError("covered calls not a subset by base count")
        total, retained = _acgt(seq), _acgt(old)
        counts[ident] = {"uncovered_acgt_bases": total,
                         "covered_acgt_bases": retained,
                         "low_coverage_acgt_bases": total - retained}
    return counts
