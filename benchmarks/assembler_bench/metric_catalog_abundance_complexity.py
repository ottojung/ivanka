"""Diagnostic fit-complexity catalogue for the abundance mixture likelihood.

These counts describe the in-sample fitted point: how many components carry
non-negligible weight and the effective number of contributing components.
They are diagnostic-only: never a penalty, ranking key, gate or input to a
composite. Missing stays distinct from zero.
"""
from benchmarks import read_metrics_abundance_complexity as complexity

STAGES = (
    ("covered", "Covered final", "MiCall whole-seed MAX at 100×"),
    ("uncovered", "Uncovered final", "MiCall whole-seed MAX at 1×"),
)

METRICS = (
    (complexity.SUPPORT_SIZE, "fitted support size", "count", "informational",
     "Number of mixture components whose fitted weight exceeds 1e-8. A lower "
     "count is simpler, but not automatically better: this is not a penalty "
     "and it changes no ranking.",
     "Counted components; unavailable with no sampled pairs or an uncertified "
     "fit; a measured zero means the assembly has no viable component."),
    (complexity.EFFECTIVE_COMPONENTS, "fitted effective components", "count",
     "informational",
     "Exponential of the Shannon entropy of the fitted weights: the effective "
     "number of components contributing mass. Uniform weights over c "
     "components give c; a single-component fit gives 1.",
     "Counted components; unavailable with no sampled pairs or an uncertified "
     "fit; a measured zero means the assembly has no viable component."),
)


def catalog():
    return {stage + "_" + key: (title + " (" + stage + ")", unit)
            for stage, _, _ in STAGES for key, title, unit, *_ in METRICS}


def explanations():
    out = {}
    for stage, _, scope in STAGES:
        head = ("Calculated from the final whole-seed MAX MiCall consensus at "
                + ("100× minimum coverage. " if stage == "covered"
                   else "1× minimum coverage. ")
                + "Common deterministic sample of at most 1,000 original pairs, "
                + "with exact terminal standard-adapter prefixes of at least "
                + "12 nt removed. Experimental. Diagnostic fit-complexity "
                + "readback; it is not a penalty, ranking key or qualification "
                + "input. ")
        for key, _, _, direction, description, denominator in METRICS:
            out[stage + "_" + key] = (head + description, denominator, scope,
                                     direction)
    return out
