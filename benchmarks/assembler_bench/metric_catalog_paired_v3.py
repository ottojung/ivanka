"""Version 3 physical-placement paired-read diagnostics, by final stage.

Additive to the version 2 catalogue in ``metric_catalog_paired``: the keys
are ``v3_``-namespaced so requesting both versions never overwrites the
version 2 identity. Version 3 counts one physical placement once, identified
by its canonical assembly sequence and fragment interval on the canonical
strand, instead of enumerating both strand representations of one locus.
"""
STAGES = (
    ("covered", "Covered final", "MiCall whole-seed MAX at 100×"),
    ("uncovered", "Uncovered final", "MiCall whole-seed MAX at 1×"),
)
METRICS = (
    ("joint_placement_fraction", "joint placement fraction", "fraction", "higher",
     "Fraction of distinct sampled original molecules with at least one "
     "physical exact joint inward placement of both mates on the same final "
     "consensus sequence, fragment length 100–800 nt (the configured fixed "
     "bounds) and at least the longer mate length, with overlap allowed. A "
     "physical placement is identified by its canonical sequence and fragment "
     "interval on the canonical strand, so the two opposite-strand "
     "representations of one locus count once. Every physical placement is "
     "enumerated; no best mapping is chosen and no sequencing errors are "
     "modeled.",
     "Pairs with at least one physical joint placement / distinct sampled "
     "molecules; unavailable with no sampled pairs."),
    ("unique_placement_fraction", "unique placement fraction", "fraction", "higher",
     "Fraction of distinct sampled original molecules with exactly one "
     "physical exact joint inward placement. Repeats can make a correct pair "
     "ambiguous, so this is not a correctness claim.",
     "Pairs with exactly one physical joint placement / distinct sampled "
     "molecules; unavailable with no sampled pairs."),
    ("ambiguous_placement_fraction", "ambiguous placement fraction", "fraction",
     "lower",
     "Fraction of distinct sampled original molecules with at least two "
     "physical exact joint inward placements. Multiplicity is counted exactly "
     "through eight placements; nine or more share one bucket, so the top "
     "bucket is a lower bound.",
     "Pairs with at least two physical joint placements / distinct sampled "
     "molecules; unavailable with no sampled pairs."),
    ("mate_concordant_fraction", "mate concordant fraction", "fraction", "higher",
     "Fraction of distinct sampled original molecules whose two mates occur "
     "on a common final consensus sequence in some relative orientation, "
     "ignoring insert length. It also counts same-strand and outward "
     "co-locations, so by itself it does not separate a wrong orientation or "
     "insert length from missing reconstruction; joint placement carries "
     "that information.",
     "Pairs whose mates share a sequence / distinct sampled molecules; "
     "unavailable with no sampled pairs."),
    ("placement_representations", "placement representations", "count",
     "unspecified",
     "Number of strand representations enumerated across all sampled "
     "molecules. It is at least the sum of the physical-placement buckets; "
     "the difference is the number of mirrored duplicates collapsed. Exact "
     "below the bucket cap and a lower bound at it. Informational only: "
     "neither higher nor lower is better.",
     "Counted strand representations; a measured zero means no pair was "
     "represented; unavailable only when the measurement is absent."),
)
PREFIX = (
    "Common deterministic sample of at most 1,000 original pairs, with exact "
    "terminal standard-adapter prefixes of at least 12 nt removed. Exact "
    "matching is a conservative lower bound; the tolerant v1 metric remains "
    "the error-tolerant view. Experimental. Distinct molecules are sampled "
    "pairs after exact-duplicate trimmed pairs (sequence and qualities) are "
    "counted once. ")


def catalog():
    return {stage + "_v3_" + key: (title + " (v3, " + stage_label + ")", unit)
            for stage, stage_label, _ in STAGES
            for key, title, unit, *_ in METRICS}


def explanations():
    out = {}
    for stage, _, scope in STAGES:
        head = ("Calculated on all final whole-seed MAX MiCall consensus sequences at "
                + ("100× minimum coverage. " if stage == "covered"
                   else "1× minimum coverage. ") + PREFIX)
        for key, _, _, direction, description, denominator in METRICS:
            out[stage + "_v3_" + key] = (head + description, denominator,
                                         scope, direction)
    return out
