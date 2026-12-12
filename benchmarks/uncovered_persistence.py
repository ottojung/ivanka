"""Depth-persistence classification for uncovered alignment bounds.

The uncovered score uses the final MiCall MAX consensus at minimum depth 1;
the covered score uses the same final output at the clinical depth 100.
A depth-1-only difference is not evidence of an assembly deficit: it can be
low-depth extension, a reference hop, or the maximum over many fragments.
This module reports which uncovered bounds survive the depth-100 rule. It
changes no score and no gate.
"""
from benchmarks.expanded.gate_metrics import sample_bounds

PERSISTENT = "persistent"
DEPTH1_ONLY = "depth1_only"
COVERED_ONLY = "covered_only"
UNDETERMINED = "undetermined"
PASS = "pass"


def classify(name, candidate, rivals, *, candidate_covered, rivals_covered,
             multi, competitors, ram_rivals=None):
    """Compare one case at both depths with the production sample rule.

    ``rivals`` and ``rivals_covered`` hold successful arms only. A rival
    observed at depth 1 but not at depth 100 makes a depth-1-only result
    undetermined rather than a pass: P3 missingness is never a win.
    """
    depth1 = sample_bounds(name, candidate, rivals, multi=multi,
                           competitors=competitors, ram_rivals=ram_rivals)
    depth100 = sample_bounds(name, candidate_covered, rivals_covered,
                             multi=multi, competitors=competitors,
                             ram_rivals=ram_rivals)
    missing = sorted(set(rivals) - set(rivals_covered))
    if depth1 and depth100:
        label = PERSISTENT
    elif depth1 and missing:
        label = UNDETERMINED
    elif depth1:
        label = DEPTH1_ONLY
    elif depth100:
        label = COVERED_ONLY
    else:
        label = PASS
    return {"name": name, "depth1_errors": depth1,
            "depth100_errors": depth100, "label": label,
            "missing_covered_rivals": missing}


def persistent_bounds(name, candidate, rivals, *, candidate_covered,
                      rivals_covered, multi, competitors, ram_rivals=None):
    """Return the depth-100 errors only when the case is persistent.

    An undetermined case returns no errors: absence of a depth-100 rival
    cannot clear a depth-1 bound.
    """
    record = classify(name, candidate, rivals,
                      candidate_covered=candidate_covered,
                      rivals_covered=rivals_covered, multi=multi,
                      competitors=competitors, ram_rivals=ram_rivals)
    return (record["depth100_errors"] if record["label"] == PERSISTENT
            else []), record
