//! Ordering and admission helpers for the residual merge round.
use super::{rolling_canonical_kmers, K};
use std::collections::HashSet;

/// A residual contig must contribute at least this many 31-mers absent from
/// every existing contig. Two hundred bases of novel sequence separates a
/// real extension or haplotype from duplicate noise.
pub(super) const MIN_NOVEL_KMERS: usize = 200;

/// One contig covering this share of a candidate's 31-mers already represents
/// it. Below it, the family explains the candidate only by switching template.
const MAX_SINGLE_SHARE: usize = 95;

/// The residual pass adds a missing path, not a second candidate pool.
pub(super) const MAX_FRESH: usize = 1;

pub(super) fn cover(seq: &[u8]) -> HashSet<u64> {
    rolling_canonical_kmers(seq).collect()
}

/// True when one existing path already represents the candidate. Collective
/// coverage by several paths is not representation: it switches template.
pub(super) fn redundant(keys: &HashSet<u64>, covers: &[HashSet<u64>]) -> bool {
    let share = |other: &HashSet<u64>| keys.intersection(other).count() * 100 / keys.len().max(1);
    covers.iter().any(|c| share(c) >= MAX_SINGLE_SHARE)
}

/// Rank fresh residual contigs by support, then original index, and drop the
/// unusable ones. Ties stay stable so the one admitted path is deterministic.
pub(super) fn rank_fresh(fresh: Vec<Vec<u8>>, support: Vec<usize>) -> Vec<(Vec<u8>, usize)> {
    let mut ranked: Vec<(usize, Vec<u8>, usize)> = fresh
        .into_iter()
        .zip(support)
        .enumerate()
        .filter(|(_, (seq, count))| seq.len() >= K && *count > 0)
        .map(|(i, (seq, count))| (i, seq, count))
        .collect();
    ranked.sort_by(|a, b| b.2.cmp(&a.2).then(a.0.cmp(&b.0)));
    ranked
        .into_iter()
        .map(|(_, seq, count)| (seq, count))
        .collect()
}

/// Rank original contigs by extension support, then length; ties stay stable
/// by index so the peeling order is deterministic. Only original contigs are
/// ranked, before any residual contig exists, so every support here shares the
/// original read-set basis (see `driver`).
pub(super) fn ranked(contigs: &[Vec<u8>], support: &[usize]) -> Vec<usize> {
    let mut order: Vec<usize> = (0..contigs.len()).collect();
    order.sort_unstable_by(|&a, &b| {
        support[b]
            .cmp(&support[a])
            .then_with(|| contigs[b].len().cmp(&contigs[a].len()))
            .then_with(|| a.cmp(&b))
    });
    order
}

/// Copy the first `limit` ranked contigs for the exact-containment filter.
pub(super) fn explaining(contigs: &[Vec<u8>], order: &[usize], limit: usize) -> Vec<Vec<u8>> {
    order
        .iter()
        .take(limit)
        .map(|&i| contigs[i].clone())
        .collect()
}
