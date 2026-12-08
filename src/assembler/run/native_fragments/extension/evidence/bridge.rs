use super::rolling_kmers as rolling_canonical_kmers;
use std::collections::HashSet;
const WINDOW: usize = 500;
const MIN_SPANNING_PAIRS: usize = 3;

fn keys_in_window(seq: &[u8], start: usize, end: usize) -> HashSet<u64> {
    let start = start.min(seq.len());
    let end = end.min(seq.len());
    if end < start + 31 {
        return HashSet::new();
    }
    let last_start = end - 31;
    rolling_canonical_kmers(seq)
        .enumerate()
        .filter(|(i, _)| *i >= start && *i <= last_start)
        .map(|(_, k)| k)
        .collect()
}

#[rustfmt::skip]
pub(super) fn junction_ok(seqs: &[Vec<u8>], seq: &[u8], junction: usize) -> bool {
    let left = keys_in_window(seq, junction.saturating_sub(WINDOW), junction.saturating_add(30).min(seq.len()));
    let right = keys_in_window(seq, junction.saturating_sub(30), junction.saturating_add(WINDOW).min(seq.len()));
    if left.is_empty() || right.is_empty() { return true; }
    let mut pairs = HashSet::new();
    let mut spanning = 0usize;
    for pair in seqs.chunks_exact(4) {
        let a: &[u8] = if pair[0] <= pair[1] { &pair[0] } else { &pair[1] };
        let b: &[u8] = if pair[2] <= pair[3] { &pair[2] } else { &pair[3] };
        if !pairs.insert((a.min(b), a.max(b))) { continue; }
        let mut local = HashSet::new();
        for read in [&pair[0], &pair[2]] { local.extend(rolling_canonical_kmers(read)); }
        if !left.is_disjoint(&local) && !right.is_disjoint(&local) {
            spanning += 1;
            if spanning >= MIN_SPANNING_PAIRS { return true; }
        }
    }
    false
}
