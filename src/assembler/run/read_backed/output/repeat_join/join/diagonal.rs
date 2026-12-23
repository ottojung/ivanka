//! Exact k-mer anchors grouped by the diagonal they imply.

use super::seed;
use super::K;
use std::collections::HashMap;

/// Minimum anchors before a diagonal is considered observed.
pub(super) const MIN_ANCHORS: usize = 10;

/// Anchor counts per offset `d`, where `x[i]` matches `y[i - d]`.
pub(super) fn counts(x: &[u8], y: &[u8], region: (usize, usize)) -> HashMap<i64, usize> {
    let index = seed::positions(y);
    let mut out = HashMap::new();
    let end = region.1.min(x.len().saturating_sub(K - 1));
    for i in region.0..end {
        if let Some(key) = seed::encode(&x[i..i + K]) {
            if let Some(&j) = index.get(&key) {
                *out.entry(i as i64 - j as i64).or_insert(0) += 1;
            }
        }
    }
    out
}

fn ranked(x: &[u8], y: &[u8], region: (usize, usize)) -> Vec<(i64, usize)> {
    let mut all: Vec<(i64, usize)> = counts(x, y, region).into_iter().collect();
    all.retain(|&(_, n)| n >= MIN_ANCHORS);
    all.sort_unstable_by_key(|&(d, n)| (std::cmp::Reverse(n), d));
    all
}

/// Best diagonals, most anchors first, ties by offset for determinism.
pub(super) fn best(x: &[u8], y: &[u8], region: (usize, usize), limit: usize) -> Vec<i64> {
    ranked(x, y, region)
        .into_iter()
        .take(limit)
        .map(|(d, _)| d)
        .collect()
}

/// Strongest diagonal and its anchor count, if any.
pub(super) fn strongest(x: &[u8], y: &[u8], region: (usize, usize)) -> Option<(i64, usize)> {
    ranked(x, y, region).into_iter().next()
}
