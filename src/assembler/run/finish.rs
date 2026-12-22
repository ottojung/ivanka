use super::{
    append_preserving_diversity, canonical_kmer, native_fragments, rolling_canonical_kmers,
    select_supported_contigs_with_kmers, write_results, write_snv_audit, FastMap, Reads,
};
mod audit;
mod reservoir;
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
) -> Result<usize, Box<dyn std::error::Error>> {
    let super::prepare::Prepared {
        reads,
        mut contigs,
        support: mut counts,
        protected,
        rescue,
        phase_variants,
        late_phase_variants,
        mas,
    } = prepared;
    // Reachable split runs before every downstream consumer (reservoir
    // pool, selection, residual/rescue appends and native fragments), so
    // no pool entry or selected contig can carry a composite this reaches.
    audit::phase_split(&mut contigs, &mut counts, &reads, protected);
    let pool = reservoir::extend(reservoir::prepare(standard, &contigs, &counts), &residual);
    let extra = (residual, rescue);
    let (mut contigs, audit) = sequence::select(contigs, counts, max, protected, &reads, extra);
    let count = reservoir::finish(
        out,
        &mut contigs,
        &reads,
        max,
        protected,
        standard,
        skip_matching_seeds,
        pool,
        phase_variants,
        late_phase_variants,
        mas,
    )?;
    let count = tandem::split(out, count)?;
    #[cfg(feature = "closed-cycle-linearization-experiment")]
    sequence::rotate(out, &reads, super::read_backed::linearize)?;
    audit::write(audit_path, &audit, &contigs, &reads.seed_counts.counts)?;
    Ok(count)
}
