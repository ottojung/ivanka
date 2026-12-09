//! Bounded edit-distance containment for one candidate read placement.
use super::tolerant::MAX_EDITS;

pub(super) fn within(window: &[u8], read: &[u8], start: usize) -> bool {
    let lo = start.saturating_sub(MAX_EDITS);
    let hi = (start + window.len() + MAX_EDITS).min(read.len());
    if hi <= lo || hi - lo + MAX_EDITS < window.len() {
        return false;
    }
    let read = &read[lo..hi];
    let limit = MAX_EDITS + 1;
    let (mut prev, mut cur) = (vec![0usize; read.len() + 1], vec![0usize; read.len() + 1]);
    for i in 1..=window.len() {
        cur[0] = i.min(limit);
        let mut row = cur[0];
        for j in 1..=read.len() {
            let sub = prev[j - 1] + usize::from(window[i - 1] != read[j - 1]);
            cur[j] = sub.min(prev[j] + 1).min(cur[j - 1] + 1).min(limit);
            row = row.min(cur[j]);
        }
        if row > MAX_EDITS {
            return false;
        }
        std::mem::swap(&mut prev, &mut cur);
    }
    prev.iter().any(|&cost| cost <= MAX_EDITS)
}
