use super::{
    append_preserving_diversity, canonical_kmer, native_fragments, rolling_canonical_kmers,
    select_supported_contigs_with_kmers, write_results, write_snv_audit, Reads,
};
use std::error::Error;
mod audit;
mod reservoir;
mod sequence;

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
        support,
        protected,
        rescue,
        phase_variants,
        late_phase_variants,
        mas,
    } = prepared;
    let pool = reservoir::prepare(standard, &contigs, &support);
    let extra = (residual, rescue);
    let selected_max = reservoir::selected_max(max, skip_matching_seeds.is_some());
    let (mut contigs, audit) =
        sequence::select(contigs, support, selected_max, protected, &reads, extra);
    let count = reservoir::finish(
        out,
        &mut contigs,
        &reads,
        max,
        selected_max,
        protected,
        standard,
        skip_matching_seeds,
        pool,
        phase_variants,
        late_phase_variants,
        mas,
    )?;
    audit::write(audit_path, &audit, &contigs, &reads.seed_counts)?;
    Ok(count)
}
