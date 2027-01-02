//! Seed layout and mismatch arithmetic for approximate containment.

use super::K;

/// Mismatches allowed: at most two percent of the needle, rounded down.
pub(super) fn budget(len: usize) -> usize {
    len * 2 / 100
}

/// Disjoint seed offsets. At most `limit` positions mismatch, so among
/// `limit + 1` disjoint windows one must match exactly (pigeonhole). None
/// when the windows cannot be disjoint 31-mers.
pub(super) fn seeds(len: usize, limit: usize) -> Option<Vec<usize>> {
    let span = len.checked_sub(K)?;
    let stride = span.checked_div(limit)?;
    (stride >= K).then(|| (0..=limit).map(|i| i * stride).collect())
}

/// Every position agrees within `limit` mismatches. N in the needle is a
/// wildcard; N in the haystack is an unknown base and counts as a mismatch,
/// so a mismatch-free seed window is always an indexed ACGT 31-mer.
pub(super) fn within(haystack: &[u8], needle: &[u8], limit: usize) -> bool {
    let mut left = limit;
    for (&h, &n) in haystack.iter().zip(needle) {
        if h != n && n != b'N' {
            if left == 0 {
                return false;
            }
            left -= 1;
        }
    }
    true
}
