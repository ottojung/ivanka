"""Scientific meaning of public MiCall metrics, including units and denominators.

Preference describes a *conventional* direction, not biological certainty.
Users must choose a direction when constructing diagnostic dominance tests.
"""
from .metric_catalog_exact import explanations as exact_explanations
from .metric_catalog_read import explanations as read_explanations
from .metric_catalog_likelihood import explanations as likelihood_explanations
from .metric_catalog_abundance import explanations as abundance_explanations
from .metric_catalog_continuity import explanations as continuity_explanations
from .metric_catalog_kernel import explanations as kernel_explanations
from .metric_catalog_kmer import explanations as kmer_explanations
from .metric_catalog_paired import explanations as paired_explanations
from .metric_catalog_paired_v3 import explanations as paired_v3_explanations
from .metric_catalog_micall import explanations as micall_explanations
from .metric_catalog_micall import stage
from .metric_catalog_micall_rules import RULES
from .px_ram_semantics import LAUNCHER_DIAGNOSTIC

# Metric key -> (definition, denominator, MiCall stage, suggested direction).
INFO = {
    "soft_clipped_reads": (
        "Primary mapped alignment records with at least one CIGAR S operation. "
        "Both ends of the same read count once here.",
        "Count; mapped primary alignment records are the reference population.",
        "Read-to-contig SAM alignment", "lower"),
    "soft_clip_events": (
        "CIGAR S operations on primary mapped reads. One read can contribute "
        "a left and right clip event.",
        "Count; per 1,000 mapped primary reads is available separately.",
        "Read-to-contig SAM alignment", "lower"),
    "soft_clipped_bases": (
        "Total nucleotide bases excluded by CIGAR S operations on primary "
        "mapped alignment records.",
        "Count; normalized per 1,000 mapped sequenced bases separately.",
        "Read-to-contig SAM alignment", "lower"),
    "clipped_read_fraction": (
        "Fraction of primary mapped read alignments carrying one or more "
        "soft clips, counting each mapped primary record once.",
        "Soft-clipped primary reads / all mapped primary reads.",
        "Read-to-contig SAM alignment", "lower"),
    "soft_clipped_bases_per_1000_read_bases": (
        "Total soft-clipped nucleotides normalized by mapped primary-read "
        "sequence bases. A shorter clipped fraction is not necessarily "
        "biologically more accurate.",
        "1,000 × clipped bases / mapped primary-read bases.",
        "Read-to-contig SAM alignment", "lower"),
    "soft_clip_events_per_1000_primary_mapped": (
        "Frequency of individual left/right CIGAR S clipping operations "
        "among mapped primary alignment records.",
        "1,000 × clip events / mapped primary reads.",
        "Read-to-contig SAM alignment", "lower"),
    "primary_mapped": (
        "Primary alignment records marked mapped in the SAM. Secondary and "
        "supplementary records are excluded; records need not be unique molecules.",
        "Count of primary mapped alignment records.",
        "Read-to-contig SAM alignment", "higher"),
    "primary_unmapped": (
        "Primary alignment records carrying the SAM unmapped flag. "
        "Not the same as a count of unmatched original read pairs.",
        "Count of primary unmapped alignment records.",
        "Read-to-contig SAM alignment", "lower"),
    "primary_mapped_fraction": (
        "Fraction of primary SAM alignment records marked mapped; this "
        "is a read-record rate, not a genome reconstruction score.",
        "Mapped primary / (mapped + unmapped primary records).",
        "Read-to-contig SAM alignment", "higher"),
    "secondary": (
        "SAM secondary alignments, including alternative placements. "
        "A large count can reflect legitimate multi-mapping rather than errors.",
        "Count of SAM secondary alignment records.",
        "Read-to-contig SAM alignment", "unspecified"),
    "supplementary": (
        "SAM supplementary alignments, often associated with split mappings. "
        "Whether more or fewer is desirable depends on the sample.",
        "Count of SAM supplementary alignment records.",
        "Read-to-contig SAM alignment", "unspecified"),
    "mean_known_mapq": (
        "Mean mapping quality among mapped primary alignment records with "
        "known MAPQ. SAM MAPQ 255 denotes unknown and is excluded.",
        "Sum of known primary MAPQ / primary records with MAPQ != 255.",
        "Read-to-contig SAM alignment", "higher"),
    "mapq_zero": (
        "Mapped primary reads assigned MAPQ 0, which indicates no mapping "
        "confidence on the SAM scale.",
        "Count of mapped primary records with MAPQ 0.",
        "Read-to-contig SAM alignment", "lower"),
    "aligned_read_bases": (
        "Primary mapped nucleotide bases represented by CIGAR M, =, or X. "
        "Excludes soft clips, insertions, and hard clips.",
        "Count of aligned query bases in primary records.",
        "Read-to-contig SAM alignment", "higher"),
    "inserted_bases": (
        "Nucleotide insertions in primary read alignments, from CIGAR I. "
        "True biological indels cannot be classified as errors from this alone.",
        "Count of CIGAR I query bases.",
        "Read-to-contig SAM alignment", "unspecified"),
    "deleted_reference_bases": (
        "Reference-consuming deletions in primary alignments, from CIGAR D. "
        "A deletion is not automatically a sequencing or assembler error.",
        "Count of CIGAR D reference bases.",
        "Read-to-contig SAM alignment", "unspecified"),
    "nuc_soft_clips_count": (
        "For each (seed, refseq.nuc.pos) in nuc.csv, take the maximum "
        "nonnegative integer clip count across overlapping region rows, "
        "then sum these maxima. This is not the SAM CIGAR S event count.",
        "Sum of max(clip) over distinct valid seed/reference positions.",
        "MiCall nucleotide summary", "unspecified"),
    "nuc_q15_mean_depth": (
        "Average nucleotide read depth among the positions represented in "
        "MiCall's quality-cutoff-15 nucleotide summary.",
        "Mean depth over represented Q15 nucleotide positions.",
        "MiCall nucleotide summary", "higher"),
    "nuc_q15_covered_fraction": (
        "Fraction of expected positions with supported Q15 nucleotide "
        "coverage, as available in MiCall's nucleotide summary.",
        "Q15-covered positions / positions examined.",
        "MiCall nucleotide summary", "higher"),
    "region_concordance_mean": (
        "Mean MiCall regional concordance between the final result and "
        "the aligned reference panel, evaluated only after assembly.",
        "Mean of valid region concordance percentages.",
        "MiCall regional concordance", "higher"),
    "final_contig_count": (
        "Number of assembled contigs passed to downstream MiCall processing. "
        "Neither more nor fewer alone proves correctness.",
        "Number of final contig records.",
        "MiCall assembler output", "unspecified"),
    "final_contig_total_bases": (
        "Sum of lengths of all final assembled contigs. Overlapping and "
        "duplicate segments are counted repeatedly.",
        "Sum of assembled contig sequence lengths.",
        "MiCall assembler output", "unspecified"),
    "final_contig_31mer_redundancy_fraction": (
        "Proportion of assembled 31-mer instances repeated in other "
        "contigs. A heuristic indicator of redundancy, not misassembly.",
        "Repeated 31-mer instances / eligible 31-mer instances.",
        "MiCall assembler output", "lower"),
}

INFO.update({key: value for key, value in micall_explanations().items()
             if key not in INFO})
# The calculation rules take precedence over older generic summaries.
INFO.update(exact_explanations())
for key,(_,description,denominator) in RULES.items():
    INFO[key]=(description,denominator,stage(key),INFO[key][3])

INFO["peak_ram_observed_mib"] = (
    "Largest one-second-sampled sum of MiCall process-tree resident memory "
    "across a container's processes; not an exact peak, may double-count "
    "shared mappings and may miss early peaks when monitoring begins mid-run.",
    "Maximum sampled process-tree RSS bytes / 1,048,576. "
    "Absent if the container was not monitored through observed exit.",
    "Host process-tree memory observer", "lower")

INFO[LAUNCHER_DIAGNOSTIC] = (
    "Peak sampled RSS of the launcher's process group only. Legacy PX "
    "receipts were sampled before container-tree binding, so this excludes "
    "the containerized MiCall processes and is not comparable peak RAM.",
    "Maximum sampled launcher-process-group RSS bytes / 1,048,576; "
    "the whole-container peak stays unavailable for those arms.",
    "Legacy launcher process-group observer", "lower")

INFO.update(kernel_explanations())


INFO.update({
    "weighted_covered_alignment_score": ("Covered alignment divided by the larger of 100 alignment points and the best observed covered alignment in this comparison roster, multiplied by one minus the smallest estimated unmapped-to-covered fraction among IVA, ABySS, Haploflow, MEGAHIT, SPAdes and Velvet. Scores are between zero and one; higher is better.", "(1 − minimum unmapped fraction) × covered alignment / max(100, best observed covered alignment). Same sample scale and weight for every method; missing fraction evidence makes the score unavailable.", "Final MiCall consensus and remapping", "higher"),
    "unmapped_to_covered_fraction": ("Estimated fraction of read observations not represented in well-covered consensus: raw unmapped read-end fraction plus the mapped fraction times the share of Q15 nucleotide depth at positions below 100×.", "Unmapped/raw + (1 − unmapped/raw) × low-depth sum / total depth; depth positions deduplicated within seed, not exact read identities.", "Final MiCall remapping and nucleotide depths", "lower"),
    "minimum_unmapped_to_covered_fraction": ("Smallest estimated unmapped-to-covered fraction among observed IVA, ABySS, Haploflow, MEGAHIT, SPAdes and Velvet on this sample. The same value is displayed for every measured method and sets the alignment weight.", "Minimum over successful reference methods with covered scores; unavailable if any such method lacks fraction evidence.", "Shared sample weight", "unspecified"),
    "covered_alignment_score": ("Final MAX alignment after MiCall's 100× clinical masking, before applying the shared sample weight.", "Same alignment units as the underlying cohort.", "Final MiCall (coverage-filtered)", "higher"),
    "uncovered_final_acgt_bases": ("Count of unambiguous A/C/G/T calls in whole-seed final MAX with minimum depth one.", "Sum across whole-seed rows; not distinct genomic positions.", "Final MiCall coverage", "higher"),
    "covered_final_acgt_bases": ("Count of unambiguous calls surviving the 100× cutoff.", "Sum across matched whole-seed MAX rows.", "Final MiCall coverage", "higher"),
    "low_coverage_acgt_bases": ("Unfiltered A/C/G/T count minus 100×-filtered A/C/G/T count. Includes masked or trimmed calls, not ambiguous symbols or X.", "Paired whole-seed MAX reports; not an independent read-depth measurement.", "Final MiCall coverage", "lower"),
    "low_coverage_acgt_fraction": ("Fraction of unambiguous unfiltered calls suppressed by the 100× cutoff.", "Suppressed calls / unfiltered A/C/G/T calls; unavailable for zero denominator.", "Final MiCall coverage", "lower"),
})

INFO.update(read_explanations())
INFO.update(likelihood_explanations())
INFO.update(kmer_explanations())
INFO.update(paired_explanations())
INFO.update(paired_v3_explanations())
INFO.update(abundance_explanations())
INFO.update(continuity_explanations())
