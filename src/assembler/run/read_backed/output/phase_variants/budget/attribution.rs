//! Single-parent attribution of one candidate against the append-entry base.

use super::{rc, K};
use std::collections::HashSet;

/// Best single-parent share and union share of `seq` over `base`, counting
/// K-mer windows with multiplicity on either strand exactly as the gate does.
pub(super) fn attribution(seq: &[u8], base: &[(String, Vec<u8>)]) -> (f64, f64) {
    let total = seq.windows(K).count();
    if total == 0 {
        return (0.0, 0.0);
    }
    let mut union: HashSet<Vec<u8>> = HashSet::new();
    let mut best = 0usize;
    for (_, other) in base {
        let reverse = rc(other);
        let words: HashSet<Vec<u8>> = other
            .windows(K)
            .chain(reverse.windows(K))
            .map(|w| w.to_vec())
            .collect();
        best = best.max(seq.windows(K).filter(|w| words.contains(*w)).count());
        union.extend(words);
    }
    let covered = seq.windows(K).filter(|w| union.contains(*w)).count();
    (best as f64 / total as f64, covered as f64 / total as f64)
}
