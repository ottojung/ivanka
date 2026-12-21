//! Decide whether supported novel paths can still add a haplotype.
//!
//! Novel paths exist to supply a second haplotype that ordinary selection
//! dropped. When the selection already holds two distinct contigs of full
//! haplotype length, the novel copies only repeat sequence that is already
//! emitted. The test uses only contig lengths and Ivanka's own k-mers.

use super::{rc, K};
use std::collections::HashSet;

/// A contig counts as full length at this share of the longest candidate.
const FULL_LENGTH: f64 = 0.8;
/// Two contigs are the same haplotype when this share of k-mers is shared.
const DUPLICATE: f64 = 0.95;

/// True when two full-length entries are distinct haplotypes.
pub(super) fn two_haplotypes(contigs: &[(String, Vec<u8>)], variants: &[Vec<u8>]) -> bool {
    let longest = contigs.iter().map(|(_, s)| s.len()).max().unwrap_or(0);
    let shortest_variant = variants.iter().map(Vec::len).min().unwrap_or(0);
    let floor = FULL_LENGTH * longest.max(shortest_variant) as f64;
    let full: Vec<&[u8]> = contigs
        .iter()
        .map(|(_, s)| s.as_slice())
        .filter(|s| s.len() as f64 >= floor)
        .collect();
    full.iter()
        .enumerate()
        .any(|(i, a)| full[i + 1..].iter().any(|b| distinct(a, b)))
}

/// True when at least half of `seq`'s k-mers already occur in one emitted
/// contig on either strand. A near-copy adds little read-covered sequence but
/// makes the downstream stitcher align another long contig.
pub(super) fn near_copy(seq: &[u8], contigs: &[(String, Vec<u8>)]) -> bool {
    contigs.iter().any(|(_, other)| {
        let reverse = rc(other);
        let words: HashSet<&[u8]> = other.windows(K).chain(reverse.windows(K)).collect();
        let total = seq.windows(K).count();
        let shared = seq.windows(K).filter(|w| words.contains(w)).count();
        total > 0 && shared * 2 >= total
    })
}

/// True when the shorter contig shares too few k-mers with the longer one.
fn distinct(a: &[u8], b: &[u8]) -> bool {
    let (short, long) = if a.len() <= b.len() { (a, b) } else { (b, a) };
    let reverse = rc(long);
    let pool: HashSet<&[u8]> = long.windows(K).chain(reverse.windows(K)).collect();
    let total = short.windows(K).count();
    let shared = short.windows(K).filter(|w| pool.contains(w)).count();
    total > 0 && (shared as f64) < DUPLICATE * total as f64
}

#[cfg(test)]
mod tests;
