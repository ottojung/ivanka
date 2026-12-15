"""Diagnostic break/support-count catalogue, separate from the signed snapshot.

These integer counts are already computed by the evaluators but were not
published as snapshot values: the shared sampling provenance (sampled and
original pair counts), continuity unsupported joins, repeat breaks,
segment totals and the v3 junction numerator/denominator counts;
paired-read reason classes and the distinct-molecule denominator; k-mer
absent / low-depth / reliable strata plus ambiguous-window and
short-contig visibility counts. They are
diagnostic-only: never merged into the signed publication catalogue, never
ranked, and never a qualification input. Missing stays distinct from zero.
"""

STAGES = (
    ("covered", "Covered final", "MiCall whole-seed MAX at 100×"),
    ("uncovered", "Uncovered final", "MiCall whole-seed MAX at 1×"),
)

METRICS = (
    ("sampled_pairs", "sampled pairs", "count", "informational",
     "Original read pairs retained by the deterministic bottom-k sample: the "
     "shared denominator of every sampled-pair fraction. The sample is "
     "finite, so differences between arms inherit sampling variance.",
     "Counted pairs; zero is a measured empty sample and is unavailable only "
     "for an absent stage."),
    ("original_pairs", "original pairs", "count", "informational",
     "All original read pairs before bottom-k sampling, when a sampling "
     "record is bound: how large the library is relative to the sample.",
     "Counted pairs; unavailable when no bound evidence carries a sampling "
     "record (missing, never zero); zero means an empty library."),
    ("unsupported_joins", "unsupported joins", "count", "lower",
     "Number of assembly junctions where a reliable link is absent, ending a "
     "supported segment. Fewer breaks means fewer unsupported joins.",
     "Counted junctions; unavailable with no sampled pairs or no usable read k-mer."),
    ("repeat_breaks", "repeat breaks", "count", "lower",
     "Number of supported-segment breaks at a repeated canonical k-mer. "
     "Fewer breaks means less repeat-induced segmentation.",
     "Counted breaks; unavailable with no sampled pairs or no usable read k-mer."),
    ("variant_segments", "variant segments", "count", "informational",
     "Number of credited segments sharing backbone k-mers with another "
     "segment. Informational; genuine variants add distinguishing k-mers.",
     "Counted segments; unavailable with no sampled pairs or no usable read k-mer."),
    ("credited_segments", "credited segments", "count", "informational",
     "Number of nonredundant credited distinct segments. Informational total.",
     "Counted segments; unavailable with no sampled pairs or no usable read k-mer."),
    ("distinct_segments", "distinct segments", "count", "informational",
     "Number of maximal duplicate-free supported runs before credit. "
     "Informational total.",
     "Counted runs; unavailable with no sampled pairs or no usable read k-mer."),
    ("observed_junctions", "observed junctions", "count", "informational",
     "Distinct canonical spanning (k+1)-mers between two consecutive "
     "reliable assembly k-mers: the denominator of "
     "junction_supported_fraction. Informational total.",
     "Counted junctions; unavailable for an absent artifact, an "
     "unavailable stage, or retained v2 continuity evidence without "
     "junction counts."),
    ("supported_junctions", "supported junctions", "count", "informational",
     "Observed junctions whose spanning (k+1)-mer is itself a reliable "
     "read link: the numerator of junction_supported_fraction. "
     "Informational total; zero is measured when a junction is observed "
     "and none is supported.",
     "Counted junctions; unavailable for an absent artifact, an "
     "unavailable stage, or retained v2 continuity evidence without "
     "junction counts."),
    ("one_mate_pairs", "one-mate pairs", "count", "lower",
     "Distinct molecules with exactly one mate present. Fewer means less "
     "missing reconstruction.",
     "Counted molecules; unavailable with no sampled pairs."),
    ("different_sequence_pairs", "different-sequence pairs", "count", "lower",
     "Distinct molecules whose mates never share a sequence. Fewer means "
     "less missing co-location.",
     "Counted molecules; unavailable with no sampled pairs."),
    ("same_strand_only_pairs", "same-strand-only pairs", "count", "lower",
     "Distinct molecules co-located only same-strand. Fewer means fewer "
     "orientation-only placements.",
     "Counted molecules; unavailable with no sampled pairs."),
    ("insert_incompatible_pairs", "insert-incompatible pairs", "count", "lower",
     "Distinct molecules concordant but outside the insert bounds. Fewer "
     "means better insert agreement.",
     "Counted molecules; unavailable with no sampled pairs."),
    ("no_mate_pairs", "no-mate pairs", "count", "lower",
     "Distinct molecules with neither mate present. Fewer means less missing "
     "sequence.",
     "Counted molecules; unavailable with no sampled pairs."),
    ("ambiguous_pair_bases", "ambiguous pair bases", "count", "informational",
     "Distinct molecules skipped for ambiguous bases. Informational.",
     "Counted molecules; unavailable with no sampled pairs."),
    ("assembly_kmers_absent", "assembly k-mers absent", "count", "lower",
     "Distinct assembly k-mers with zero read support. Fewer means less "
     "unsupported sequence.",
     "Counted k-mers; unavailable with no sampled pairs or no usable read k-mer."),
    ("assembly_kmers_low_depth", "assembly k-mers low depth", "count",
     "informational",
     "Distinct assembly k-mers observed below reliability. Informational; "
     "low depth is not absence.",
     "Counted k-mers; unavailable with no sampled pairs or no usable read k-mer."),
    ("assembly_kmers_reliable", "assembly k-mers reliable", "count",
     "informational",
     "Distinct assembly k-mers meeting reliability. Informational total.",
     "Counted k-mers; unavailable with no sampled pairs or no usable read k-mer."),
    ("assembly_ambiguous_windows", "assembly ambiguous windows", "count",
     "informational",
     "Assembly k-windows omitted for ambiguous bases. Informational.",
     "Counted windows; unavailable with no usable read k-mer when counted "
     "alongside strata."),
    ("assembly_contigs", "assembly contigs", "count", "informational",
     "Distinct non-empty canonical contigs. Makes short-only assemblies "
     "visible.",
     "Counted contigs; unavailable in retained v2 reports without contig counts."),
    ("assembly_short_contigs", "assembly short contigs", "count", "informational",
     "Distinct contigs shorter than k with no k-window. Informational.",
     "Counted contigs; unavailable in retained v2 reports without contig counts."),
    ("observed_read_kmers", "observed read k-mers", "count", "informational",
     "Distinct canonical read k-mers observed in the sample. Informational denominator.",
     "Counted k-mers; unavailable with no sampled pairs or no usable read k-mer."),
    ("reliable_read_kmers", "reliable read k-mers", "count", "informational",
     "Distinct read k-mers meeting reliability. Informational denominator.",
     "Counted k-mers; unavailable with no sampled pairs or no usable read k-mer."),
    ("distinct_molecules", "distinct molecules", "count", "informational",
     "Distinct sampled original molecules after collapsing exact duplicates. "
     "Shared denominator for all fractions.",
     "Counted molecules; unavailable with no sampled pairs."),
    ("duplicate_pairs", "duplicate pairs", "count", "informational",
     "Sampled pairs collapsing to an already-seen molecule. Informational.",
     "Counted pairs; unavailable with no sampled pairs."),
    ("read_rejected_windows", "read rejected windows", "count", "informational",
     "Read k-windows omitted for ambiguous bases or low quality. Informational.",
     "Counted windows; unavailable with no sampled pairs."),
    ("placed_pairs", "placed pairs", "count", "informational",
     "Distinct molecules with at least one joint placement. Informational total.",
     "Counted molecules; unavailable with no sampled pairs."),
    ("unique_pairs", "unique pairs", "count", "informational",
     "Distinct molecules with exactly one joint placement. Informational total.",
     "Counted molecules; unavailable with no sampled pairs."),
    ("ambiguous_pairs", "ambiguous pairs", "count", "informational",
     "Distinct molecules with at least two joint placements. Informational total.",
     "Counted molecules; unavailable with no sampled pairs."),
)


def catalog():
    return {stage + "_" + key: (title + " (" + stage + ")", unit)
            for stage, _, _ in STAGES for key, title, unit, *_ in METRICS}


def explanations():
    out = {}
    for stage, _, scope in STAGES:
        head = ("Calculated on all final whole-seed MAX MiCall consensus sequences at "
                + ("100× minimum coverage. " if stage == "covered"
                   else "1× minimum coverage. ")
                + "Common deterministic sample of at most 1,000 original pairs, with exact "
                + "terminal standard-adapter prefixes of at least 12 nt removed. "
                + "Experimental. Diagnostic-only break/support counts. ")
        for key, _, _, direction, description, denominator in METRICS:
            out[stage + "_" + key] = (head + description, denominator, scope,
                                      direction)
    return out
