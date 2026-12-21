use super::{audit, reservoir, sequence, Reads};
use std::error::Error;

/// Run the whole finish stage: pre-selection split, support selection with the
/// residual/rescue appends, seeded retention, final split and output write.
/// Returns the unphased SNV audit, final contigs, reads and written count so the
/// caller can record the audit independently of the FASTA.
type Finished = (Vec<(Vec<u8>, usize)>, Vec<Vec<u8>>, Reads, usize);

#[allow(clippy::too_many_arguments)]
pub(super) fn run(
    out: &str,
    max: usize,
    standard: bool,
    prepared: super::super::prepare::Prepared,
    residual: Vec<Vec<u8>>,
    skip_matching_seeds: Option<&str>,
) -> Result<Finished, Box<dyn Error>> {
    let super::super::prepare::Prepared {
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
    let lineage = audit::phase_split(&mut contigs, &mut counts, &reads, protected);
    let pool = reservoir::prepare(standard, &contigs, &counts);
    let ((mut contigs, audit), lineage) = sequence::select(
        contigs,
        counts,
        max,
        protected,
        &reads,
        (residual, rescue),
        lineage,
    );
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
        lineage,
    )?;
    let count = super::tandem::split(out, count)?;
    Ok((audit, contigs, reads, count))
}
