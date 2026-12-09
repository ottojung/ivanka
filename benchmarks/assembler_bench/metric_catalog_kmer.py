"""Additive molecule-deduplicated k-mer support diagnostics, by final stage."""
STAGES = (
    ("covered", "Covered final", "MiCall whole-seed MAX at 100×"),
    ("uncovered", "Uncovered final", "MiCall whole-seed MAX at 1×"),
)
METRICS = (
    ("molecule_kmer_recall", "molecule k-mer recall", "fraction", "higher",
     "Fraction of reliable distinct canonical 31-mers in sampled original reads "
     "present in the candidate sequences. Exact-duplicate read pairs count as one "
     "sequenced molecule. Reliable means Q15 throughout and observed in at least "
     "three distinct original molecules.",
     "Distinct reliable read 31-mers also in assembly / distinct reliable read "
     "31-mers; unavailable if no reliable words."),
    ("molecule_kmer_precision", "molecule k-mer precision", "fraction", "higher",
     "Fraction of distinct canonical assembly 31-mers supported by reliable sampled "
     "read 31-mers. Exact-duplicate read pairs count as one sequenced molecule. Low "
     "coverage can make correct sequence appear unsupported.",
     "Distinct assembly 31-mers present in the reliable read set / distinct "
     "assembly 31-mers; unavailable for an empty denominator or no reliable words."),
    ("assembly_kmer_observed_fraction", "assembly k-mer observed fraction",
     "fraction", "higher",
     "Fraction of distinct canonical assembly 31-mers seen at least once in the "
     "sampled original reads. Together with precision this separates absent "
     "support from support below the reliability threshold: a word seen once or "
     "twice is low depth, not absent.",
     "Distinct assembly 31-mers with at least one read observation / distinct "
     "assembly 31-mers; unavailable with no sampled pairs or an empty assembly."),
    ("read_kmer_reliable_fraction", "read k-mer reliable fraction", "fraction",
     "higher",
     "Fraction of distinct observed canonical read 31-mers meeting the reliability "
     "threshold of three distinct molecules. Separates low-depth read words from "
     "reliable ones; it is not a measure of assembly quality.",
     "Distinct read 31-mers observed in at least three molecules / distinct "
     "observed read 31-mers; unavailable if no read words."),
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
