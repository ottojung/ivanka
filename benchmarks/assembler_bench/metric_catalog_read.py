"""Reference-independent original-read diagnostic catalogue, by exact output stage."""
LEGACY_NATIVE = ("native", "Native assembly", "Native assembly FASTA")
STAGES = (
    ("covered", "Covered final", "MiCall whole-seed MAX at 100×"),
    ("uncovered", "Uncovered final", "MiCall whole-seed MAX at 1×"),
)
METRICS = (
    ("seeded_mean_pair_nll_upper_bound", "negative log likelihood (upper bound)",
     "nats / pair", "lower",
     "Mean negative log probability in a uniform contig, fragment and strand mixture with Phred substitution errors and a 1% noise component. Seed-based summation omits some possible placements, so this is an upper bound rather than the exact likelihood. No fitted abundance or indel model.",
     "Sum of seeded negative log likelihoods / all sampled original pairs; unavailable if the placement budget is exceeded."),
    ("read_kmer_recall", "read k-mer recall", "fraction", "higher",
     "Fraction of reliable distinct canonical 31-mers in sampled original reads present in the candidate sequences. Reliable means Q15 throughout and observed in at least three original read pairs.",
     "Distinct reliable read 31-mers also in assembly / distinct reliable read 31-mers; unavailable if no reliable words."),
    ("read_kmer_precision", "read k-mer precision", "fraction", "higher",
     "Fraction of distinct canonical assembly 31-mers supported by reliable sampled read 31-mers. Low coverage can make correct sequence appear unsupported.",
     "Distinct assembly 31-mers present in reliable read set / distinct assembly 31-mers; unavailable for an empty denominator or no reliable words."),
    ("read_supported_continuity_nt", "read-supported continuity", "nt", "higher",
     "Mean longest non-repeating contiguous run of reliable 31-mers joined by supported 32-mers, over distinct reliable read words. Overlapping duplicate contigs do not inflate it; local support does not prove long-range phase.",
     "Sum of each reliable read word's longest supported span (zero if absent) / distinct reliable read words; unavailable if no reliable words."),
    ("paired_read_consistency", "paired-read consistency", "fraction", "higher",
     "Share of original paired reads with at least one inward same-contig placement, insert length 100–800 nt and up to three substitutions per mate (or fewer for very short reads). Any compatible placement counts; not necessarily a unique molecule or correct phase.",
     "Compatible sampled original read pairs / all sampled original read pairs; unavailable if no pairs or placement budget exceeded."),
)
PREFIX = ("Common deterministic sample of at most 1,000 original pairs, with exact "
          "terminal standard-adapter prefixes of at least 12 nt removed. Experimental. ")


def catalog(*, legacy=False):
    if legacy:
        return {stage+"_"+key:(title+" "+label,unit)
                for stage,title,_ in (LEGACY_NATIVE,*STAGES)
                for key,label,unit,*_ in METRICS}
    names = {
        "seeded_mean_pair_nll_upper_bound":"Negative log likelihood upper bound",
        "read_kmer_recall":"K-mer recall",
        "read_kmer_precision":"K-mer precision",
        "read_supported_continuity_nt":"Read-supported continuity",
        "paired_read_consistency":"Paired-read consistency",
    }
    return {stage+"_"+key:(names[key]+" ("+stage+")",unit)
            for stage,_,_ in STAGES for key,_,unit,*_ in METRICS}


def explanations(*, legacy=False):
    if legacy:
        return {stage+"_"+key:(PREFIX+description,denominator,scope,direction)
                for stage,_,scope in (LEGACY_NATIVE,*STAGES)
                for key,_,_,direction,description,denominator in METRICS}
    def consensus(text):
        return (text.replace("uniform contig,","uniform consensus sequence,")
                .replace("candidate sequences","final consensus sequences")
                .replace("assembly 31-mers","consensus 31-mers")
                .replace("in assembly","in the final consensuses")
                .replace("other contigs","other consensus sequences")
                .replace("duplicate contigs","duplicate consensus sequences")
                .replace("same-contig placement","same-consensus placement"))
    return {stage+"_"+key:(
                "Calculated on all final whole-seed MAX MiCall consensus sequences at "
                +("100× minimum coverage. " if stage=="covered" else "1× minimum coverage. ")
                +PREFIX+consensus(description),consensus(denominator),scope,direction)
            for stage,_,scope in STAGES
            for key,_,_,direction,description,denominator in METRICS}
