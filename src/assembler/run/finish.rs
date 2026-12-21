use super::{
    append_preserving_diversity, canonical_kmer, native_fragments, rolling_canonical_kmers,
    select_supported_contigs_with_kmers, write_results, write_snv_audit, FastMap, Reads,
};
use std::error::Error;
mod audit;
mod lineage;
#[cfg(test)]
mod lineage_tests;
mod reservoir;
mod run;
mod sequence;
mod tandem;

// Selection uses only read-supported contigs. The ordinary FASTA is
// independent of the optional evidence-only SNV audit, which cannot infer
// an independent molecule or silently modify the selected contigs.
pub(super) fn write(
    out: &str,
    max: usize,
    audit_path: Option<&str>,
    standard: bool,
    prepared: super::prepare::Prepared,
    residual: Vec<Vec<u8>>,
    skip_matching_seeds: Option<&str>,
) -> Result<usize, Box<dyn Error>> {
    let (audit, contigs, reads, count) =
        run::run(out, max, standard, prepared, residual, skip_matching_seeds)?;
    audit::write(audit_path, &audit, &contigs, &reads.seed_counts)?;
    Ok(count)
}
