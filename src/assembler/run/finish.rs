use super::{
    append_preserving_diversity, canonical_kmer, native_fragments, rolling_canonical_kmers,
    select_supported_contigs, select_supported_contigs_with_kmers, write_results, write_snv_audit,
    Reads,
};
use std::error::Error;
mod audit;
mod reservoir;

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
    let super::prepare::Prepared {
        reads,
        contigs,
        support: supporting_counts,
        protected: protected_seed_count,
        rescue,
    } = prepared;
    let pool = reservoir::prepare(standard, &contigs, &supporting_counts);
    let (mut contigs, audit) = audit::select(
        contigs,
        supporting_counts,
        max,
        protected_seed_count,
        audit_path,
        &reads,
    );
    super::super::run_seed::residual::append(&mut contigs, residual, max, protected_seed_count);
    if let Some(rescue) = rescue {
        // Never exceed the user-requested max-contigs cap. Replace only a
        // non-protected path whose canonical 31-mers remain represented;
        // otherwise withhold the rescue to avoid losing distinct evidence.
        append_preserving_diversity(&mut contigs, rescue, max, protected_seed_count);
    }
    let count = reservoir::finish(
        out,
        &mut contigs,
        &reads,
        max,
        protected_seed_count,
        standard,
        skip_matching_seeds,
        pool,
    )?;
    audit::write(audit_path, &audit, &contigs, &reads.seed_counts)?;
    Ok(count)
}
