//! Shared-sequence guard: refuse the join when `y` windows outside its
//! repeated prefix share canonical k-mers with `x` outside its suffix
//! beyond a small exact percentage. Related strains share sequence
//! throughout; repeat-collapsed halves of one genome share none.
use super::rc;
use std::collections::HashSet;

/// Shared canonical 15-mers above this percent refuse the join.
pub(super) const MAX_SHARED_PCT: usize = 1;
const KMER: usize = 15;

fn canonical(window: &[u8]) -> Vec<u8> {
    let rev = rc(window);
    if rev.as_slice() < window {
        rev
    } else {
        window.to_vec()
    }
}

pub(super) fn shared_refused(x: &[u8], y: &[u8], overlap: usize) -> bool {
    let x_end = x.len().saturating_sub(overlap);
    let x_set: HashSet<Vec<u8>> = (0..x_end.saturating_sub(KMER - 1))
        .map(|i| canonical(&x[i..i + KMER]))
        .collect();
    let total = y.len().saturating_sub(overlap).saturating_sub(KMER - 1);
    if total == 0 {
        return true;
    }
    let shared = (overlap..overlap + total)
        .filter(|&i| x_set.contains(&canonical(&y[i..i + KMER])))
        .count();
    shared * 100 > MAX_SHARED_PCT * total
}
