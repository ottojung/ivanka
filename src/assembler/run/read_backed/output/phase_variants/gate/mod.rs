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
#[cfg_attr(feature = "haplotype-cluster-experiment", allow(dead_code))]
pub(super) fn two_haplotypes(contigs: &[(String, Vec<u8>)], variants: &[Vec<u8>]) -> bool {
    let full = full_length(contigs, variants);
    full.iter()
        .enumerate()
        .any(|(i, a)| full[i + 1..].iter().any(|b| distinct(a, b)))
}

/// Entries long enough to represent a whole haplotype.
pub(super) fn full_length<'a>(
    contigs: &'a [(String, Vec<u8>)],
    variants: &[Vec<u8>],
) -> Vec<&'a [u8]> {
    let longest = contigs.iter().map(|(_, s)| s.len()).max().unwrap_or(0);
    let shortest_variant = variants.iter().map(Vec::len).min().unwrap_or(0);
    let floor = FULL_LENGTH * longest.max(shortest_variant) as f64;
    contigs
        .iter()
        .map(|(_, s)| s.as_slice())
        .filter(|s| s.len() as f64 >= floor)
        .collect()
}

/// Count of `candidate`'s k-mers and how many of them occur in `other` on
/// either strand.
fn shared(candidate: &[u8], other: &[u8]) -> (usize, usize) {
    let reverse = rc(other);
    let words: HashSet<&[u8]> = other.windows(K).chain(reverse.windows(K)).collect();
    let total = candidate.windows(K).count();
    let common = candidate.windows(K).filter(|w| words.contains(w)).count();
    (common, total)
}

/// True when at least half of `candidate`'s k-mers occur in `other`.
pub(super) fn shares(candidate: &[u8], other: &[u8]) -> bool {
    let (common, total) = shared(candidate, other);
    total > 0 && common * 2 >= total
}

/// True when at least half of `seq`'s k-mers already occur in one emitted
/// contig on either strand. A near-copy adds little read-covered sequence but
/// makes the downstream stitcher align another long contig.
pub(super) fn near_copy(seq: &[u8], contigs: &[(String, Vec<u8>)]) -> bool {
    contigs.iter().any(|(_, other)| shares(seq, other))
}

/// True when the shorter contig shares too few k-mers with the longer one.
fn distinct(a: &[u8], b: &[u8]) -> bool {
    let (short, long) = if a.len() <= b.len() { (a, b) } else { (b, a) };
    let (common, total) = shared(short, long);
    total > 0 && (common as f64) < DUPLICATE * total as f64
}

#[cfg(feature = "haplotype-cluster-experiment")]
mod cluster;
#[cfg(feature = "haplotype-cluster-experiment")]
pub(super) use cluster::several;

#[cfg(test)]
mod tests;
