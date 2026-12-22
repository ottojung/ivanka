//! Iterative residual extension inside the ordinary assembly.
//!
//! After the ordinary assembly, pairs whose two mates are already explained
//! by emitted contigs are removed, the unchanged assembler runs on what is
//! left, and only genuinely novel contigs are appended. The pass is
//! reference-blind: it consults original reads and Ivanka's own output only.
//!
//! Support counts are only comparable within the read set that produced them.
//! The pass therefore runs on a private copy: fresh contigs leave without
//! their counts, and `append` admits them after count-based selection. They
//! never reach `ranked_candidates` or `supported_snv_alternative`, whose
//! inputs stay in original-read units; final admission is the full-read
//! read-backed evidence.

mod driver;
mod explained;
mod merge;
mod mosaic;
mod order;
mod pairs;
mod span;
#[cfg(test)]
mod tests;

use super::{
    assemble_candidates, balanced_seed_candidates, encode, rc, rolling_canonical_kmers, FastMap,
    Reads, K,
};

/// Rounds run by the ordinary invocation. Each round peels one more contig
/// only after the previous round succeeded, so two rounds reach the measured
/// stopping point while bounding the repeated candidate search.
pub(crate) const DEFAULT_ROUNDS: usize = 2;

/// Re-assemble residual pairs, peeling one more contig after each success.
/// Selection inputs are read-only: fresh contigs are returned separately so
/// their residual-read support never mixes with original-read support.
pub(crate) fn extend(
    reads: &Reads,
    contigs: &[Vec<u8>],
    support: &[usize],
    rounds: usize,
) -> Result<Vec<Vec<u8>>, String> {
    let mut assembled = contigs.to_vec();
    let mut counts = support.to_vec();
    driver::extend_with(
        reads,
        &mut assembled,
        &mut counts,
        rounds,
        assemble_residual,
    )?;
    Ok(assembled.split_off(contigs.len()))
}

/// Append fresh contigs after count-based selection. No support value crosses
/// this boundary, so mixed read-set bases cannot change ranking outcomes.
pub(crate) fn append(
    contigs: &mut Vec<Vec<u8>>,
    fresh: Vec<Vec<u8>>,
    max: usize,
    protected: usize,
) {
    for seq in mosaic::union_novel(contigs, fresh) {
        super::append_preserving_diversity(contigs, seq, max, protected);
    }
}

/// One round of the ordinary candidate pipeline on residual reads.
fn assemble_residual(
    reads: &Reads,
    contigs: &mut Vec<Vec<u8>>,
    support: &mut Vec<usize>,
) -> Result<(), String> {
    let candidates = balanced_seed_candidates(&reads.seed_counts);
    let (mut phases, mut late) = (Vec::new(), Vec::new());
    assemble_candidates(candidates, reads, contigs, support, &mut phases, &mut late)
}
