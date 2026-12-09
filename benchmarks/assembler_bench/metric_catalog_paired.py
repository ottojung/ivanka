"""Additive joint paired-read consistency diagnostics, by final stage."""
STAGES = (
    ("covered", "Covered final", "MiCall whole-seed MAX at 100×"),
    ("uncovered", "Uncovered final", "MiCall whole-seed MAX at 1×"),
)
METRICS = (
    ("joint_placement_fraction", "joint placement fraction", "fraction", "higher",
     "Fraction of distinct sampled original molecules with at least one exact "
     "joint inward placement of both mates on the same final consensus "
     "sequence, fragment length inside the configured insert bounds and "
     "overlap allowed. Every placement is enumerated; no best mapping is "
     "chosen and no sequencing errors are modeled.",
     "Pairs with at least one joint placement / distinct sampled molecules; "
     "unavailable with no sampled pairs."),
    ("unique_placement_fraction", "unique placement fraction", "fraction", "higher",
     "Fraction of distinct sampled original molecules with exactly one exact "
     "joint inward placement. Repeats can make a correct pair ambiguous, so "
     "this is not a correctness claim.",
     "Pairs with exactly one joint placement / distinct sampled molecules; "
     "unavailable with no sampled pairs."),
    ("ambiguous_placement_fraction", "ambiguous placement fraction", "fraction",
     "lower",
     "Fraction of distinct sampled original molecules with at least two exact "
     "joint inward placements. Multiplicity is counted exactly up to nine and "
     "then bucketed, so the top bucket is a lower bound.",
     "Pairs with at least two joint placements / distinct sampled molecules; "
     "unavailable with no sampled pairs."),
    ("mate_concordant_fraction", "mate concordant fraction", "fraction", "higher",
     "Fraction of distinct sampled original molecules whose two mates occur "
     "on a common final consensus sequence in some relative orientation, "
     "ignoring insert length. Separates missing reconstruction from a wrong "
     "orientation or insert length.",
     "Pairs whose mates share a sequence / distinct sampled molecules; "
     "unavailable with no sampled pairs."),
)


def catalog():
    return {stage + "_" + key: (title + " (" + stage + ")", unit)
            for stage, _, _ in STAGES for key, title, unit, *_ in METRICS}


def explanations():
    return {stage + "_" + key: (
        "Calculated on all final whole-seed MAX MiCall consensus sequences at "
        + ("100× minimum coverage. " if stage == "covered" else "1× minimum coverage. ")
        + "Common deterministic sample of at most 1,000 original pairs, with exact "
        "terminal standard-adapter prefixes of at least 12 nt removed. Exact "
        "matching is a conservative lower bound; the tolerant v1 metric remains "
        "the error-tolerant view. Experimental. " + description, denominator,
        scope, direction)
        for stage, _, scope in STAGES
        for key, _, _, direction, description, denominator in METRICS}
