use super::span;
const MAX_DIFFER: usize = 3;

/// How far the read-on repeats the start: a genome's own terminal repeat
/// matches it base for base and is kept; another strain's copy is cut where
/// a window of `window_len` bases first holds `MAX_DIFFER` differences.
pub(super) fn matching(tail: &[u8], head: &[u8], window_len: usize) -> usize {
    let differ: Vec<bool> = tail.iter().zip(head).map(|(a, b)| a != b).collect();
    let mut window = 0;
    for (t, &d) in differ.iter().enumerate() {
        window += usize::from(d);
        if t >= window_len {
            window -= usize::from(differ[t - window_len]);
        }
        if window >= MAX_DIFFER {
            return (t + 1).saturating_sub(window_len);
        }
    }
    tail.len()
}

/// Every path cut where it stops repeating its own start, or `None` when no
/// path changes.
pub(super) fn cycles(seqs: &[Vec<u8>]) -> Option<Vec<Vec<u8>>> {
    let cut: Vec<_> = seqs.iter().map(|s| s[..span(s)].to_vec()).collect();
    (cut != seqs).then_some(cut)
}
