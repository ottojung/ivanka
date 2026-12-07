//! Iterative residual extension inside the ordinary assembly.
//!
//! After the ordinary assembly, pairs whose two mates are already explained
//! by emitted contigs are removed, the unchanged assembler runs on what is
//! left, and only genuinely novel contigs are appended. The pass is
//! reference-blind: it consults original reads and Ivanka's own output only.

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
    assemble_candidates, balanced_seed_candidates, encode, rc, rolling_canonical_kmers, Reads, K,
};

/// Rounds run by the ordinary invocation. Each round peels one more contig
/// only after the previous round succeeded, so two rounds reach the measured
/// stopping point while bounding the repeated candidate search.
pub(crate) const DEFAULT_ROUNDS: usize = 2;

/// Re-assemble residual pairs, peeling one more contig after each success.
pub(crate) fn extend(
    reads: &Reads,
    contigs: &mut Vec<Vec<u8>>,
    support: &mut Vec<usize>,
    rounds: usize,
) -> Result<usize, String> {
    driver::extend_with(reads, contigs, support, rounds, assemble_residual)
}

/// One round of the ordinary candidate pipeline on residual reads.
fn assemble_residual(
    reads: &Reads,
    contigs: &mut Vec<Vec<u8>>,
    support: &mut Vec<usize>,
) -> Result<(), String> {
    let candidates = balanced_seed_candidates(&reads.seed_counts);
    assemble_candidates(candidates, reads, contigs, support)
}
