//! A path can run from the end of one genome into the start of a second,
//! homologous genome through their shared terminal repeat, or wrap past its
//! own end into its own start. Such a contig holds two homologous copies in
//! tandem. It is split into the two copies, and a piece that only repeats
//! another written contig is dropped. Reference-blind: only Ivanka's own
//! output is consulted.
mod band;
mod bridge;
mod contained;
mod detect;
mod fasta;
mod pair;
mod rewrite;
#[cfg(feature = "closed-cycle-linearization-experiment")]
pub(super) use fasta::{read, write};
#[cfg(all(test, feature = "tandem-homolog-split-experiment"))]
mod pair_tests;
#[cfg(all(test, feature = "tandem-homolog-split-experiment"))]
mod split_tests;
#[cfg(all(test, feature = "tandem-homolog-split-experiment"))]
mod tests;
use super::{encode, rc, read_backed, rolling_canonical_kmers, FastMap, Reads, K};

/// Rewrite the FASTA at `path`; return the number of contigs it now holds.
pub(super) fn split(
    path: &str,
    written: usize,
    reads: &Reads,
    max: usize,
) -> std::io::Result<usize> {
    let count = rewrite::tandem(path, written)?;
    let count = bridge::run(path, count, reads, max)?;
    let count = contained::drop(path, count, reads)?;
    #[cfg(feature = "closed-cycle-linearization-experiment")]
    super::sequence::rotate(path, reads, super::super::read_backed::linearize)?;
    Ok(count)
}
