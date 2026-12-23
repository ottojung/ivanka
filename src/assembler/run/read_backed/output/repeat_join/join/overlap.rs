//! Longest near-identical overlap between two sequences on one diagonal.

use super::diagonal;
use super::{MIN_IDENTITY_PCT, MIN_OVERLAP};

pub(super) struct Overlap {
    pub(super) len: usize,
    pub(super) x0: usize,
    pub(super) y0: usize,
}

/// Best overlap where a suffix side of `x` meets a prefix side of `y`.
pub(super) fn best(x: &[u8], y: &[u8]) -> Option<Overlap> {
    let mut best: Option<Overlap> = None;
    for d in diagonal::best(x, y, (0, x.len()), 4) {
        let lo = d.max(0) as usize;
        let hi = (d + y.len() as i64).clamp(0, x.len() as i64) as usize;
        let Some((start, len, mismatches)) = window(lo, hi, |i| x[i] == y[(i as i64 - d) as usize])
        else {
            continue;
        };
        if len < MIN_OVERLAP || (len - mismatches) * 100 < MIN_IDENTITY_PCT * len {
            continue;
        }
        let candidate = Overlap {
            len,
            x0: start,
            y0: (start as i64 - d) as usize,
        };
        if best.as_ref().is_none_or(|b| candidate.len > b.len) {
            best = Some(candidate);
        }
    }
    best
}

/// Longest window whose mismatch share stays within the identity floor.
fn window(lo: usize, hi: usize, same: impl Fn(usize) -> bool) -> Option<(usize, usize, usize)> {
    let allowed = 100 - MIN_IDENTITY_PCT;
    let (mut left, mut mismatches) = (lo, 0usize);
    let mut best = (lo, 0usize, 0usize);
    for right in lo..hi {
        if !same(right) {
            mismatches += 1;
        }
        while mismatches * 100 > (right + 1 - left) * allowed {
            if !same(left) {
                mismatches -= 1;
            }
            left += 1;
        }
        if right + 1 - left > best.1 {
            best = (left, right + 1 - left, mismatches);
        }
    }
    (best.1 > 0).then_some(best)
}
