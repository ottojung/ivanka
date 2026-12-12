"""Diagnostic native-stage catalogue, separate from the signed snapshot.

Native contigs are caller-declared unauthenticated FASTA scored on the same
shared original-pair sample as the final stages. These keys are
diagnostic-only: they are never merged into the signed publication
catalogue, never ranked, and never a qualification input. They exist so
that native and final reconstructions can be reported side by side without
mixing unauthenticated native values into covered/uncovered final values.
"""

STAGES = (
    ("native", "Native diagnostic", "Caller-declared native contig FASTA"),
)

# Metric keys mirror the final-stage v1, v2 and opt-in v3 value families plus
# the separate abundance fit-complexity diagnostic family. Titles, units and
# directions match the final-stage catalogue wording; only the provenance
# prefix differs. Counts use unit count and a no-preference direction note in
# the explanations. The v3 entries are the physical-placement revision of the
# paired-read values (``v3_`` namespaced so both revisions can be shown) plus
# the representation count that makes mirrored duplicates visible.
METRICS = (
    ("seeded_mean_pair_nll_upper_bound", "negative log likelihood (upper bound)",
     "nats / pair", "lower"),
    ("read_kmer_recall", "read k-mer recall", "fraction", "higher"),
    ("read_kmer_precision", "read k-mer precision", "fraction", "higher"),
    ("read_supported_continuity_nt", "read-supported continuity", "nt", "higher"),
    ("paired_read_consistency", "paired-read consistency", "fraction", "higher"),
    ("molecule_kmer_recall", "molecule k-mer recall", "fraction", "higher"),
    ("molecule_kmer_precision", "molecule k-mer precision", "fraction", "higher"),
    ("assembly_kmer_observed_fraction", "assembly k-mer observed fraction",
     "fraction", "higher"),
    ("read_kmer_reliable_fraction", "read k-mer reliable fraction", "fraction",
     "higher"),
    ("nonredundant_supported_nt", "nonredundant supported length", "nt", "higher"),
    ("longest_supported_segment_nt", "longest supported segment", "nt", "higher"),
    ("assembly_supported_fraction", "assembly supported fraction", "fraction",
     "higher"),
    ("read_word_covered_fraction", "read-word covered fraction", "fraction",
     "higher"),
    ("junction_supported_fraction", "junction supported fraction", "fraction",
     "higher"),
    ("joint_placement_fraction", "joint placement fraction", "fraction", "higher"),
    ("unique_placement_fraction", "unique placement fraction", "fraction", "higher"),
    ("ambiguous_placement_fraction", "ambiguous placement fraction", "fraction",
     "lower"),
    ("mate_concordant_fraction", "mate concordant fraction", "fraction", "higher"),
    ("exact_mean_pair_nll", "exact mean pair NLL", "nats / pair", "lower"),
    ("abundance_fitted_mean_pair_nll", "abundance fitted mean pair NLL",
     "nats / pair", "lower"),
    ("abundance_cross_fitted_mean_pair_nll", "abundance cross-fitted mean pair NLL",
     "nats / pair", "lower"),
    ("abundance_uniform_mean_pair_nll", "abundance uniform mean pair NLL",
     "nats / pair", "lower"),
    ("abundance_fitted_support_size", "abundance fitted support size",
     "count", "informational"),
    ("abundance_fitted_effective_components",
     "abundance fitted effective components", "count", "informational"),
    ("v3_joint_placement_fraction", "v3 joint placement fraction", "fraction",
     "higher"),
    ("v3_unique_placement_fraction", "v3 unique placement fraction", "fraction",
     "higher"),
    ("v3_ambiguous_placement_fraction", "v3 ambiguous placement fraction",
     "fraction", "lower"),
    ("v3_mate_concordant_fraction", "v3 mate concordant fraction", "fraction",
     "higher"),
    ("v3_placement_representations", "v3 placement representations", "count",
     "unspecified"),
)


def catalog():
    return {"native_" + key: (title + " (native)", unit)
            for key, title, unit, _ in METRICS}


def explanations():
    out = {}
    head = ("Calculated on caller-declared native contigs with the common "
            "deterministic sample of at most 1,000 original pairs, with exact "
            "terminal standard-adapter prefixes of at least 12 nt removed. "
            "Diagnostic-only, unauthenticated, not publication-eligible. "
            "Experimental. ")
    no_denominator = {
        "abundance_fitted_support_size",
        "abundance_fitted_effective_components",
    }
    explicit_denominator = {
        "v3_placement_representations": (
            "Counted strand representations; a measured zero means no pair "
            "was represented; unavailable only when the measurement is absent."
        ),
    }
    for key, _, _, direction in METRICS:
        out["native_" + key] = (
            head + "Same definition as the final-stage value of the same bare "
            "name; reported separately so native and final reconstructions "
            "are never mixed.",
            (explicit_denominator[key]
             if key in explicit_denominator else
             "None; describes the native fitted weight vector. Unavailable "
             "with no sampled pairs or an uncertified fit (missing, never "
             "zero), or when the native artifact is absent."
             if key in no_denominator else
             "Same denominator as the final-stage value of the same bare name; "
             "unavailable when the corresponding final-stage value would be "
             "unavailable, or when the native artifact is absent."),
            "Caller-declared native contig FASTA",
            direction,
        )
    return out
