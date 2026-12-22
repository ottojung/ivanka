//! A path can run from the end of one genome into the start of a second,
//! homologous genome through their shared terminal repeat, or wrap past its
//! own end into its own start. Such a contig holds two homologous copies in
//! tandem. It is split into the two copies, and a piece that only repeats
//! another written contig is dropped. Reference-blind: only Ivanka's own
//! output is consulted.
mod band;
mod bridge;
mod detect;
mod fasta;
mod pair;
#[cfg(feature = "closed-cycle-linearization-experiment")]
pub(super) use fasta::{read, write};
#[cfg(all(test, feature = "tandem-homolog-split-experiment"))]
mod pair_tests;
#[cfg(all(test, feature = "tandem-homolog-split-experiment"))]
mod split_tests;
#[cfg(all(test, feature = "tandem-homolog-split-experiment"))]
mod tests;
use super::{encode, rc, rolling_canonical_kmers, FastMap, Reads, K};

/// Rewrite the FASTA at `path`; return the number of contigs it now holds.
pub(super) fn split(
    path: &str,
    written: usize,
    reads: &Reads,
    max: usize,
) -> std::io::Result<usize> {
    if !cfg!(feature = "tandem-homolog-split-experiment") {
        return bridge::run(path, written, reads, max);
    }
    let records = fasta::read(path)?;
    let mut out: Vec<(String, Vec<u8>, bool)> = Vec::new();
    let mut pairs: Vec<(usize, usize, usize)> = Vec::new();
    for (id, seq) in records {
        let Some(t) = detect::find(&seq) else {
            out.push((id, seq, false));
            continue;
        };
        let (len, first_end, second_start) = (seq.len(), t.first_end, t.second_start);
        eprintln!(
            "IVANKA_TANDEM_SPLIT {id} len={len} first_end={first_end} second_start={second_start}"
        );
        let first = out.len();
        out.push((id.clone(), seq[..t.first_end].to_vec(), true));
        out.push((id + "_tandem", seq[t.second_start..].to_vec(), true));
        pairs.push((first, first + 1, t.first_end - t.second_start));
    }
    if pairs.is_empty() {
        return bridge::run(path, written, reads, max);
    }
    pair::reconcile(&mut out, &pairs);
    fasta::write(path, &out)?;
    #[cfg(feature = "closed-cycle-linearization-experiment")]
    super::sequence::rotate(path, reads, super::super::read_backed::linearize)?;
    bridge::run(path, written, reads, max)
}
