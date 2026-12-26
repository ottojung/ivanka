//! A mosaic contig, none of whose 31-mers is new and no one of the other
//! contigs holds 95% of, adds no sequence, only work for MiCall downstream.
//! Such contigs are dropped, last written first, while at least one copy of
//! every 31-mer stays, so the written k-mers never change. A contig inside
//! one other contig is left to the tandem and repeat stages.
use super::{fasta, rolling_canonical_kmers};
#[cfg(test)]
mod tests;
use std::collections::{HashMap, HashSet};

/// Rewrite the FASTA at `path` without contained contigs; return its count.
pub(super) fn drop(path: &str, count: usize) -> std::io::Result<usize> {
    let records = fasta::read(path)?;
    let seqs: Vec<&[u8]> = records.iter().map(|(_, s)| s.as_slice()).collect();
    let keep = keep(&seqs);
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

fn keep(seqs: &[&[u8]]) -> Vec<bool> {
    let words: Vec<HashSet<u64>> = seqs
        .iter()
        .map(|s| rolling_canonical_kmers(s).collect())
        .collect();
    let mut copies: HashMap<u64, usize> = HashMap::new();
    for &k in words.iter().flatten() {
        *copies.entry(k).or_default() += 1;
    }
    let mut keep = vec![true; seqs.len()];
    for i in (0..seqs.len()).rev() {
        let inside = |j: usize| words[i].iter().filter(|k| words[j].contains(k)).count() * 20;
        let single = (0..seqs.len()).any(|j| j != i && keep[j] && inside(j) >= words[i].len() * 19);
        if !words[i].is_empty() && !single && words[i].iter().all(|k| copies[k] > 1) {
            keep[i] = false;
            words[i]
                .iter()
                .for_each(|k| *copies.get_mut(k).unwrap() -= 1);
        }
    }
    keep
}
