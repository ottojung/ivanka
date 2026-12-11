"""Additive read-supported continuity diagnostics, by final stage."""
STAGES = (
    ("covered", "Covered final", "MiCall whole-seed MAX at 100×"),
    ("uncovered", "Uncovered final", "MiCall whole-seed MAX at 1×"),
)
METRICS = (
    ("nonredundant_supported_nt", "nonredundant supported length", "nt", "higher",
     "Total length of maximal duplicate-free assembly segments of reliable "
     "31-mers joined by reliable 32-mers, credited longest first so identical "
     "segments and shared backbone k-mers count once. A genuine variant is "
     "credited for its distinguishing k-mers only. Bases are merged only "
     "within each distinct sequence, so overlapping fragments can credit "
     "homologous flanking bases twice. Exact-duplicate read pairs count as "
     "one sequenced molecule.",
     "Union of assembly bases covered by credited novel 31-mers, merged across "
     "adjacent or overlapping blocks within each distinct sequence; "
     "unavailable with no sampled pairs or no usable read k-mer."),
    ("longest_supported_segment_nt", "longest supported segment", "nt", "higher",
     "Length of the longest maximal duplicate-free supported segment in the "
     "assembly. A repeat breaks the segment rather than padding it, and an "
     "unsupported join or unreliable k-mer ends it. Reported with the total "
     "and coverage values, never alone. Local read support does not establish "
     "long-range phase across repeats or distant variants, so a recombinant "
     "joining distant variant sites can still form one supported segment.",
     "Longest supported segment span in nt; unavailable with no usable read "
     "k-mer."),
    ("assembly_supported_fraction", "assembly supported fraction", "fraction",
     "higher",
     "Fraction of distinct canonical assembly 31-mers that lie in a supported "
     "segment. Low depth can leave correct sequence unsupported; this is read "
     "support, not base correctness. Every reliable assembly k-mer lies in "
     "some supported segment, even a single-k-mer one, so this fraction "
     "measures reliable-k-mer support rather than junction continuity.",
     "Distinct assembly 31-mers in supported segments / distinct assembly "
     "31-mers; unavailable for an empty assembly or no usable read k-mer."),
    ("read_word_covered_fraction", "read-word covered fraction", "fraction",
     "higher",
     "Fraction of reliable distinct read 31-mers that appear in some supported "
     "assembly segment. Separates missing reconstruction from unsupported "
     "assembly sequence.",
     "Reliable read 31-mers in supported segments / distinct reliable read "
     "31-mers; unavailable if no reliable read word. With usable reads but "
     "none reliable, the assembly fraction is a measured 0 while this "
     "fraction is unavailable."),
    ("junction_supported_fraction", "junction supported fraction", "fraction",
     "higher",
     "Fraction of distinct assembly junctions between two reliable 31-mers "
     "whose spanning 32-mer is itself a reliable read link. A junction is "
     "identified by its canonical spanning 32-mer, so a repeated or "
     "duplicated junction counts once; ambiguous windows create no junction. "
     "Unlike the assembly k-mer intersection fraction, a false join between "
     "two reliable k-mers lowers this value unless the identical junction is "
     "also a genuine reliable link elsewhere. Local read links do not "
     "establish long-range phase across repeats or variants. "
     "Exact-duplicate read pairs count as one sequenced molecule.",
     "Distinct canonical 32-mers spanning two consecutive reliable assembly "
     "31-mers that are reliable read links / all distinct canonical 32-mers "
     "spanning two consecutive reliable assembly 31-mers; unavailable when "
     "none is observed, so a measured 0 requires at least one observed "
     "junction and none supported."),
)

# Wording published before the rigor-audit revision, retained verbatim so
# signed snapshots carrying it stay readable (see site_validation).
LEGACY_DESCRIPTIONS = {
    "nonredundant_supported_nt": (
        "Total length of maximal duplicate-free assembly segments of reliable "
        "31-mers joined by reliable 32-mers, credited longest first so identical "
        "segments and shared backbone count once. A genuine variant is credited "
        "for its distinguishing k-mers only. Exact-duplicate read pairs count as "
        "one sequenced molecule.",
        "Union of assembly bases covered by credited novel 31-mers, merged across "
        "adjacent or overlapping blocks so a false join adds no phantom length; "
        "unavailable with no sampled pairs or no usable read k-mer."),
    "longest_supported_segment_nt": (
        "Length of the longest maximal duplicate-free supported segment in the "
        "assembly. A repeat breaks the segment rather than padding it, and an "
        "unsupported join or unreliable k-mer ends it. Reported with the total "
        "and coverage values, never alone.",
        "Longest supported segment span in nt; unavailable with no usable read "
        "k-mer."),
    "assembly_supported_fraction": (
        "Fraction of distinct canonical assembly 31-mers that lie in a supported "
        "segment. Low depth can leave correct sequence unsupported; this is read "
        "support, not base correctness.",
        "Distinct assembly 31-mers in supported segments / distinct assembly "
        "31-mers; unavailable for an empty assembly or no usable read k-mer."),
    "read_word_covered_fraction": (
        "Fraction of reliable distinct read 31-mers that appear in some supported "
        "assembly segment. Separates missing reconstruction from unsupported "
        "assembly sequence.",
        "Reliable read 31-mers in supported segments / distinct reliable read "
        "31-mers; unavailable if no reliable read word."),
}
LEGACY_PREFIX = (
    "Common deterministic sample of at most 1,000 original pairs, with exact "
    "terminal standard-adapter prefixes of at least 12 nt removed. Experimental. ")
CURRENT_PREFIX = (
    "Common deterministic sample of at most 1,000 original pairs, with exact "
    "terminal standard-adapter prefixes of at least 12 nt removed. Experimental. "
    "Reliable means Q15 throughout and observed in at least three distinct "
    "original molecules. ")


def catalog():
    return {stage + "_" + key: (title + " (" + stage + ")", unit)
            for stage, _, _ in STAGES for key, title, unit, *_ in METRICS}


def explanations(*, legacy_description=False):
    prefix = LEGACY_PREFIX if legacy_description else CURRENT_PREFIX
    out = {}
    for stage, _, scope in STAGES:
        head = ("Calculated on all final whole-seed MAX MiCall consensus sequences at "
                + ("100× minimum coverage. " if stage == "covered"
                   else "1× minimum coverage. ") + prefix)
        for key, _, _, direction, description, denominator in METRICS:
            if legacy_description and key in LEGACY_DESCRIPTIONS:
                description, denominator = LEGACY_DESCRIPTIONS[key]
            out[stage + "_" + key] = (head + description, denominator, scope,
                                      direction)
    return out
