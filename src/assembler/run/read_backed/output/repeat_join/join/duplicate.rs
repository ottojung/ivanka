//! Reciprocal near-containment, the duplicate test used elsewhere.

use super::rc;
use std::collections::HashSet;

const KMER: usize = 15;
const PERCENT: usize = 95;

fn canonical(window: &[u8]) -> Vec<u8> {
    let reverse = rc(window);
    if reverse.as_slice() < window {
        reverse
    } else {
        window.to_vec()
    }
}

fn keys(seq: &[u8]) -> HashSet<Vec<u8>> {
    (0..seq.len().saturating_sub(KMER - 1))
        .map(|i| canonical(&seq[i..i + KMER]))
        .collect()
}

/// True when each sequence explains at least 95% of the other's k-mers.
pub(super) fn duplicate(a: &[u8], b: &[u8]) -> bool {
    let (x, y) = (keys(a), keys(b));
    if x.is_empty() || y.is_empty() {
        return true;
    }
    let common = x.intersection(&y).count();
    common * 100 >= x.len() * PERCENT && common * 100 >= y.len() * PERCENT
}
