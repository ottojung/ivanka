//! A path can run from the end of one genome into the start of a second,
//! homologous genome through their shared terminal repeat, or wrap past its
//! own end into its own start. Such a contig holds two homologous copies in
//! tandem. It is split into the two copies, and a piece that only repeats
//! another written contig is dropped. Reference-blind: only Ivanka's own
//! output is consulted.
mod band;
mod detect;
mod divide;
mod fasta;
mod keep;
#[cfg(all(test, feature = "tandem-homolog-split-experiment"))]
mod tests;

pub(super) use super::{rolling_canonical_kmers, FastMap};

/// Rewrite the FASTA at `path`; return the number of contigs it now holds.
pub(super) fn split(path: &str, written: usize) -> std::io::Result<usize> {
    if !cfg!(feature = "tandem-homolog-split-experiment") {
        return Ok(written);
    }
    divide::split(path, written)
}
