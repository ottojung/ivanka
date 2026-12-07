"""Additive read-supported continuity diagnostics, by final stage."""
STAGES = (
    ("covered", "Covered final", "MiCall whole-seed MAX at 100×"),
    ("uncovered", "Uncovered final", "MiCall whole-seed MAX at 1×"),
)
METRICS = (
    ("nonredundant_supported_nt", "nonredundant supported length", "nt", "higher",
     "Total length of maximal duplicate-free assembly segments of reliable "
     "31-mers joined by reliable 32-mers, credited longest first so identical "
     "segments and shared backbone count once. A genuine variant is credited "
     "for its distinguishing k-mers only. Exact-duplicate read pairs count as "
     "one sequenced molecule.",
     "Union of assembly bases covered by credited novel 31-mers, merged across "
     "adjacent or overlapping blocks so a false join adds no phantom length; "
     "unavailable with no sampled pairs or no usable read k-mer."),
    ("longest_supported_segment_nt", "longest supported segment", "nt", "higher",
     "Length of the longest maximal duplicate-free supported segment in the "
     "assembly. A repeat breaks the segment rather than padding it, and an "
     "unsupported join or unreliable k-mer ends it. Reported with the total "
     "and coverage values, never alone.",
     "Longest supported segment span in nt; unavailable with no usable read "
     "k-mer."),
    ("assembly_supported_fraction", "assembly supported fraction", "fraction",
     "higher",
     "Fraction of distinct canonical assembly 31-mers that lie in a supported "
     "segment. Low depth can leave correct sequence unsupported; this is read "
     "support, not base correctness.",
     "Distinct assembly 31-mers in supported segments / distinct assembly "
     "31-mers; unavailable for an empty assembly or no usable read k-mer."),
    ("read_word_covered_fraction", "read-word covered fraction", "fraction",
     "higher",
     "Fraction of reliable distinct read 31-mers that appear in some supported "
     "assembly segment. Separates missing reconstruction from unsupported "
     "assembly sequence.",
     "Reliable read 31-mers in supported segments / distinct reliable read "
     "31-mers; unavailable if no reliable read word."),
)


def catalog():
    return {stage + "_" + key: (title + " (" + stage + ")", unit)
            for stage, _, _ in STAGES for key, title, unit, *_ in METRICS}


def explanations():
    return {stage + "_" + key: (
        "Calculated on all final whole-seed MAX MiCall consensus sequences at "
        + ("100× minimum coverage. " if stage == "covered" else "1× minimum coverage. ")
        + "Common deterministic sample of at most 1,000 original pairs, with exact "
        "terminal standard-adapter prefixes of at least 12 nt removed. Experimental. "
        + description, denominator, scope, direction)
        for stage, _, scope in STAGES
        for key, _, _, direction, description, denominator in METRICS}
