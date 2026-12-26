//! A mosaic contig, none of whose 31-mers is new and no one of the other
//! contigs holds 95% of, adds no sequence, only work for MiCall downstream.
//! Such contigs are dropped, the one with the fewest exactly placed read
//! pairs first (a mosaic loses the pairs across its junction), while at least
//! one copy of every 31-mer stays, so the written k-mers never change. A contig inside
//! one other contig is left to the tandem and repeat stages.
use super::{fasta, read_backed, rolling_canonical_kmers, Reads};
mod choose;
use choose::keep;
#[cfg(test)]
mod tests;

/// Rewrite the FASTA at `path` without contained contigs; return its count.
/// Only MiCall's unconfigured (`standard`) call; seeded and audit runs keep
/// their contigs.
pub(in super::super) fn drop(
    path: &str,
    count: usize,
    reads: &Reads,
    standard: bool,
) -> std::io::Result<usize> {
    if !standard {
        return Ok(count);
    }
    let records = fasta::read(path)?;
    let seqs: Vec<&[u8]> = records.iter().map(|(_, s)| s.as_slice()).collect();
    let Some(support) = read_backed::placed_pairs(&seqs, reads) else {
        return Ok(count);
    };
    let keep = keep(&seqs, &support);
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
