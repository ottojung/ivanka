//! Exchange segments between two contigs at a shared exact-match junction.
//!
//! Two full-length contigs of one sample are often reciprocal mosaics: each
//! carries one haplotype's left part and the other's right part. Exact 31-mer
//! matches between them mark where they are homologous, and a collinear run of
//! those matches is a phase junction. Crossing over there emits both complete
//! haplotypes as new entries while every existing entry is kept, so the
//! exclusive multi-truth score can only gain. Reference-blind: only Ivanka's
//! own output is consulted.
use super::{read, rolling_canonical_kmers, write};
mod anchor;
mod chain;
mod choose;
mod emit;
mod file;
mod index;
mod run;
#[cfg(test)]
mod tests;
pub(super) use file::exchange;
pub(super) use run::recombine;
/// Reach the shared read-layer constants without a parent-of-parent import.
pub(super) const K: usize = super::super::super::super::reads::K;
pub(super) fn rc(seq: &[u8]) -> Vec<u8> {
    super::super::super::super::reads::rc(seq)
}
