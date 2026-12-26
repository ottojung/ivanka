use super::{
    append_preserving_diversity, canonical_kmer, encode, native_fragments, rc, read_backed,
    rolling_canonical_kmers, select_with_read_depth, write_results, write_snv_audit, FastMap,
    Reads, K,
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
        mas,
    } = prepared;
    // With --phase-split, the reachable split runs before every downstream
    // consumer (reservoir pool, selection, residual/rescue appends and native
    // fragments). By default it does nothing and composites pass, as in beta 1.
    audit::phase_split(&mut contigs, &mut counts, &reads, protected);
    let pool = reservoir::extend(reservoir::prepare(standard, &contigs, &counts), &residual);
    let extra = (residual, rescue);
    let (mut contigs, audit) = sequence::select(contigs, counts, max, protected, &reads, extra);
    let (count, candidates) = reservoir::finish(
        out,
        &mut contigs,
        &reads,
        max,
        protected,
        standard,
        skip_matching_seeds,
        pool,
        mas,
    )?;
    let count = tandem::split(out, count, &reads, max)?;
    let count = tandem::drop_contained(out, count, &reads, standard)?;
    audit::write(audit_path, &audit, &contigs, &reads.seed_counts.counts)?;
    if let Some(candidates) = candidates {
        crate::model::after_write(standard, out, &candidates, &reads.seqs);
    }
    Ok(count)
}
