"""Meaning-based UI taxonomy; source stage is provenance, not a category."""
from .metric_catalog_exact import catalog as exact_catalog
from .metric_catalog_kernel import catalog as kernel_catalog
from .metric_catalog_read import catalog as read_catalog
from .metric_catalog_likelihood import catalog as likelihood_catalog
from .metric_catalog_kmer import catalog as kmer_catalog
from .metric_catalog_paired import catalog as paired_catalog
from .metric_catalog_paired_v3 import catalog as paired_v3_catalog
from .metric_catalog_abundance import catalog as abundance_catalog
from .metric_catalog_continuity import catalog as continuity_catalog

CATEGORIES = (
    "Reference agreement", "Reconstruction quality", "Read agreement",
    "Coverage and depth", "Contig structure", "Resource usage",
)
CONTEXT = frozenset(("minimum_unmapped_to_covered_fraction",))
GROUPS = (
    ("score", "covered_alignment_score", "weighted_covered_alignment_score",
     "average_concordance", "region_concordance_mean", "region_concordance_covered_mean",
     *CONTEXT),
    ("uncovered_final_acgt_bases", "covered_final_acgt_bases",
     "low_coverage_acgt_bases", "low_coverage_acgt_fraction",
     *(k for k in read_catalog() if any(k.endswith(s) for s in
        ("read_kmer_recall", "read_kmer_precision", "read_supported_continuity_nt"))),
     *(k for k in kmer_catalog() if any(k.endswith(s) for s in
        ("molecule_kmer_recall", "molecule_kmer_precision",
         "assembly_kmer_observed_fraction"))),
     *continuity_catalog()),
    ("soft_clipped_reads", "soft_clip_events", "soft_clipped_bases", "clipped_read_fraction",
     "soft_clipped_bases_per_1000_read_bases", "soft_clip_events_per_1000_primary_mapped",
     "primary_mapped", "primary_unmapped", "primary_mapped_fraction", "secondary", "supplementary",
     "mean_known_mapq", "mapq_zero", "aligned_read_bases", "inserted_bases",
     "deleted_reference_bases", "nuc_soft_clips_count", "unique_aligned_fragments",
     "mapped_fragments", "multimap_capped_pairs", "multimap_oversized_pairs",
     "records", "duplicates", "mapq_unknown", "read_bases", "left_clip_events",
     "right_clip_events", "left_clipped_bases", "right_clipped_bases",
     "soft_clip_length_max", "mean_soft_clip_event_length", "unmapped_to_covered_fraction",
     *(k for k in read_catalog() if any(k.endswith(s) for s in
        ("seeded_mean_pair_nll_upper_bound", "paired_read_consistency"))),
     *(k for k in kmer_catalog() if k.endswith("read_kmer_reliable_fraction")),
     *likelihood_catalog(), *abundance_catalog(), *paired_catalog(),
     *paired_v3_catalog()),
    ("nuc_q15_mean_depth", "nuc_q15_covered_fraction", "nuc_q15_total_depth",
     "nuc_q15_positions_covered", "average_read_depth", "total_read_depth",
     "reference_bases_ge_100", "exact_uncovered_bases", "exact_uncovered_fraction",
     "exact_uncovered_overlapped_bases", "multimap_max_depth_total", "multimap_avg_depth_total",
     "multimap_max_depth_mean", "multimap_avg_depth_mean", *exact_catalog()),
    ("final_contig_count", "final_contig_total_bases", "final_contig_31mer_redundancy_fraction",
     "final_contig_unknown_count", "final_contig_exact_duplicates", "stitched_contig_count",
     "unstitched_contig_count"),
    ("seconds", "peak_ram_observed_mib", "observed_launcher_group_peak_rss_mib", *kernel_catalog()),
)
CATEGORY = {key: group for group, keys in zip(CATEGORIES, GROUPS, strict=True) for key in keys}
assert len(CATEGORY) == sum(map(len, GROUPS))
