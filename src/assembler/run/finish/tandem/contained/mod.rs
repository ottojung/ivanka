//! A mosaic contig, none of whose 31-mers is new and no one of the other
//! contigs holds 95% of, adds no sequence, only work for MiCall downstream.
//! Such a contig is dropped when next to no read pair places on it and on no
//! other kept contig (an assembly mosaic's junctions have no read support of
//! their own; a real recombinant's do), never the longest contig, one at a
//! time, while at least one copy of every 31-mer stays, so the written k-mers
//! never change. A contig inside one other contig is left to the tandem and
//! repeat stages.
use super::{fasta, read_backed, rolling_canonical_kmers, Reads};
mod choose;
mod copies;
mod words;
use choose::keep;
#[cfg(test)]
mod tests;
#[cfg(test)]
mod tests_copies;
#[cfg(test)]
mod tests_cover;

/// Rewrite the FASTA at `path` without contained contigs; return its count.
/// Only MiCall's unconfigured (`standard`) call; seeded and audit runs keep
/// their contigs.
pub(in super::super) fn drop(
    path: &str,
    count: usize,
    reads: &Reads,
    standard: bool,
) -> std::io::Result<usize> {
    if !standard || count < 3 {
        return Ok(count);
    }
    let records = fasta::read(path)?;
    let seqs: Vec<&[u8]> = records.iter().map(|(_, s)| s.as_slice()).collect();
    let mut masks = None;
    let mut keep = keep(&seqs, || {
        masks = read_backed::placed_masks(&seqs, reads);
        masks.clone()
    });
    let ask = || read_backed::placed_masks(&seqs, reads);
    copies::drop(&seqs, masks, ask, &mut keep);
    if keep.iter().all(|&k| k) {
        return Ok(count);
    }
    for (id, _) in records
        .iter()
        .zip(&keep)
        .filter(|(_, &k)| !k)
        .map(|(r, _)| r)
    {
        eprintln!("IVANKA_CONTAINED_DROP {id}");
    }
    let kept: Vec<_> = records
        .into_iter()
        .zip(keep)
        .filter_map(|((id, seq), k)| k.then_some((id, seq, false)))
        .collect();
    fasta::write(path, &kept)
}
