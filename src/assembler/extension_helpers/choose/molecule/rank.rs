//! Allele rank and ratio checks for molecule-aware extension consensus.

use super::trace::trace;

/// Rank an allele by distinct molecules first, then reads. Ties keep the
/// lowest base index, matching the ordinary consensus.
#[cfg(feature = "umi-molecule-majority")]
pub(super) fn rank(i: usize, counts: [usize; 4], molecules: [usize; 4]) -> usize {
    #[cfg(feature = "umi-molecule-majority-trace")]
    eprintln!("majority-step at={i} counts={counts:?} molecules={molecules:?}");
    let mut best = 0;
    for j in 1..4 {
        if (molecules[j], counts[j]) > (molecules[best], counts[best]) {
            best = j;
        }
    }
    trace(i, counts, molecules, best);
    best
}

/// The chosen allele must hold at least `min_ratio` of the strongest other
/// allele's distinct-molecule count.
#[cfg(feature = "umi-molecule-majority")]
pub(super) fn ratio_ok(
    rank: usize,
    _counts: [usize; 4],
    molecules: [usize; 4],
    min_ratio: usize,
) -> bool {
    let other = (0..4)
        .filter(|&j| j != rank)
        .map(|j| molecules[j])
        .max()
        .unwrap_or(0);
    molecules[rank] >= min_ratio.saturating_mul(other)
}

/// Ordinary read-majority rank.
#[cfg(not(feature = "umi-molecule-majority"))]
pub(super) fn rank(counts: [usize; 4], _molecules: [usize; 4]) -> usize {
    counts
        .iter()
        .position(|n| *n == *counts.iter().max().unwrap())
        .unwrap()
}
