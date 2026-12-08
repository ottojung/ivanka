//! Reference-blind reconciliation of a fresh contig against emitted ones.
//!
//! A fresh contig can join a real haplotype to a block copied from another
//! emitted contig at a repeat. A block boundary is trusted only when an
//! original read spans it; that supports adjacency, not haplotype purity.

mod runs;

use super::{encode, rc, rolling_canonical_kmers, Reads, K};

/// Longest shared block accepted without read support. Short repeats are
/// ordinary; the retained foreign blocks measured 913 and 1605 bases.
const MIN_FOREIGN_BLOCK: usize = 300;

/// True when `fresh` carries an unsupported long shared block of an emitted
/// contig, so it must not be appended as a clean extension.
pub(super) fn reject(reads: &Reads, contigs: &[Vec<u8>], fresh: &[u8]) -> bool {
    for (start, end, source) in runs::of_sources(contigs, fresh) {
        if end - start < MIN_FOREIGN_BLOCK {
            continue;
        }
        for junction in [start, end] {
            if junction == 0 || junction == fresh.len() {
                continue;
            }
            if !super::span::supported(reads, fresh, junction) {
                eprintln!(
                    "IVANKA_RESIDUAL mosaic_block={}..{} source={} junction={} unsupported",
                    start, end, source, junction
                );
                return true;
            }
        }
    }
    false
}
