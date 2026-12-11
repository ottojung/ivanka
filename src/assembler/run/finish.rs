use super::{
    append_preserving_diversity, canonical_kmer, native_fragments, rolling_canonical_kmers,
    select_supported_contigs_with_kmers, write_results, write_snv_audit, Reads,
};
use std::error::Error;
mod audit;
mod lineage;
#[cfg(test)]
mod lineage_tests;
mod reservoir;

// Selection uses only read-supported contigs. The ordinary FASTA is
// independent of the optional evidence-only SNV audit, which cannot infer
// an independent molecule or silently modify the selected contigs.
pub(super) fn write(
    out: &str,
    max: usize,
    path: Option<&str>,
    standard: bool,
    prepared: super::prepare::Prepared,
    residual: Vec<Vec<u8>>,
    skip_matching_seeds: Option<&str>,
) -> Result<usize, Box<dyn Error>> {
    let super::prepare::Prepared {
        reads,
        mut contigs,
        support: mut counts,
        protected,
        rescue,
        mas,
    } = prepared;
    // Reachable split runs before every downstream consumer (reservoir
    // pool, selection, residual/rescue appends and native fragments), so
    // no pool entry or selected contig can carry a composite this reaches.
    let lineage = audit::phase_split(&mut contigs, &mut counts, &reads, protected);
    let pool = reservoir::prepare(standard, &contigs, &counts);
    let ((mut contigs, audit), lineage) =
        audit::select(contigs, counts, max, protected, &reads, lineage);
    super::super::run_seed::residual::append(&mut contigs, residual, max, protected);
    if let Some(rescue) = rescue {
        // Never exceed the user-requested max-contigs cap. Replace only a
        // non-protected path whose canonical 31-mers remain represented;
        // otherwise withhold the rescue to avoid losing distinct evidence.
        append_preserving_diversity(&mut contigs, rescue, max, protected);
    }
    let count = reservoir::finish(
        out,
        &mut contigs,
        &reads,
        max,
        protected,
        standard,
        skip_matching_seeds,
        pool,
        mas,
        lineage,
    )?;
    audit::write(path, &audit, &contigs, &reads.seed_counts)?;
    Ok(count)
}
