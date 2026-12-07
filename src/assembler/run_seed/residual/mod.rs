//! Opt-in iterative residual extension prototype.
//!
//! After the ordinary assembly, pairs whose two mates are already explained
//! by emitted contigs are removed, the unchanged assembler runs on what is
//! left, and only genuinely novel contigs are appended. The pass is
//! reference-blind: it consults original reads and Ivanka's own output only.

mod driver;
mod explained;
mod merge;
mod order;
mod pairs;
#[cfg(test)]
mod tests;

use super::{assemble_candidates, balanced_seed_candidates, rc, rolling_canonical_kmers, Reads, K};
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
