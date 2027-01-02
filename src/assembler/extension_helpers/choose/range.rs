//! Bounds over suffixes sorted lexicographically.
//!
//! Suffixes sharing a fixed prefix form one contiguous range. Inside it they
//! are ordered by the next byte, with exhausted suffixes first, so a base
//! group and its count are found without rescanning every suffix.

use super::base::code;

/// First index whose suffix is no longer than `at`.
pub(super) fn exhausted(suffixes: &[&[u8]], lo: usize, hi: usize, at: usize) -> usize {
    let (mut lo, mut hi) = (lo, hi);
    while lo < hi {
        let mid = (lo + hi) / 2;
        if suffixes[mid].len() <= at {
            lo = mid + 1;
        } else {
            hi = mid;
        }
    }
    lo
}

/// First index whose byte at `at` is greater than (`above`) or at least
/// (`!above`) `base`; suffixes already past `at` sort before every byte.
pub(super) fn edge(
    suffixes: &[&[u8]],
    lo: usize,
    hi: usize,
    at: usize,
    base: u8,
    above: bool,
) -> usize {
    let (mut lo, mut hi) = (lo, hi);
    while lo < hi {
        let mid = (lo + hi) / 2;
        let value = suffixes[mid].get(at);
        let before = if above {
            value <= Some(&base)
        } else {
            value < Some(&base)
        };
        if before {
            lo = mid + 1;
        } else {
            hi = mid;
        }
    }
    lo
}

/// Count coded bases at `at`, exactly as one pass over the range would.
pub(super) fn count(suffixes: &[&[u8]], lo: usize, hi: usize, at: usize, counts: &mut [usize; 4]) {
    let mut start = exhausted(suffixes, lo, hi, at);
    while start < hi {
        let base = suffixes[start][at];
        let end = edge(suffixes, start, hi, at, base, true);
        if let Some(index) = code(base) {
            counts[index] += end - start;
        }
        start = end;
    }
}
