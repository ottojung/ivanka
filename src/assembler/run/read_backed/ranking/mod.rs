mod independent;
pub(super) mod join;
mod rescue;
use super::scoring::Statistics;
use super::{encode, index, rc, rolling_canonical_kmers, scoring, Entry, Reads, K};
pub(super) use independent::append as append_independent;
pub(super) use independent::wide_masks;
pub(super) use rescue::recover;
use std::cmp::Ordering;

/// Split a lone primary that joins two flanks through one repeat copy.
pub(super) fn split_collapsed(output: &mut Vec<Entry>, reads: &Reads) {
    if output.len() == 1 {
        independent::split::collapsed(output, reads);
    }
}

#[cfg(feature = "independent-fusion-split")]
pub(super) fn split_fusion(output: &mut Vec<Entry>, reads: &Reads) {
    if output.len() == 1 {
        independent::split::emit(output, reads);
    }
}

/// Read-covered breadth squared, weighted by supporting original fragments.
fn compare(a: usize, b: usize, contigs: &[Vec<u8>], stats: &Statistics) -> Ordering {
    let (x, y) = (stats.coverage[a] as u128, stats.coverage[b] as u128);
    let (p, q) = (stats.pairs[a] as u128, stats.pairs[b] as u128);
    let (m, n) = (
        contigs[a].len().saturating_sub(30).max(1) as u128,
        contigs[b].len().saturating_sub(30).max(1) as u128,
    );
    let ratio = (y * y * q * m).cmp(&(x * x * p * n));
    ratio
        .then_with(|| (y * q).cmp(&(x * p)))
        .then_with(|| y.cmp(&x))
        .then_with(|| q.cmp(&p))
        .then_with(|| contigs[b].len().cmp(&contigs[a].len()))
        .then_with(|| a.cmp(&b))
}

pub(super) fn best(contigs: &[Vec<u8>], stats: &Statistics) -> usize {
    (0..contigs.len())
        .min_by(|&a, &b| compare(a, b, contigs, stats))
        .expect("caller requires at least one contig")
}

pub(super) fn best_with_pairs(contigs: &[Vec<u8>], reads: &Reads, stats: &Statistics) -> usize {
    independent::prefer(contigs, reads, stats, best(contigs, stats))
}

/// Re-check every final contig after terminal polish.
#[cfg(any(
    feature = "post-polish-fusion-split-experiment",
    all(test, feature = "independent-fusion-split")
))]
pub(super) fn split_fusion_final(output: &mut Vec<Entry>, reads: &Reads) {
    independent::split::emit(output, reads);
}
