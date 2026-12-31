use super::kmers::Kmers;
use super::K;
use std::collections::HashMap;

/// Compared bases before the primary's end, and the identity they need.
const WINDOW: usize = 150;
const MIN_COMPARED: usize = 60;
const IDENTITY: (usize, usize) = (95, 100);
/// The primary's end k-mers tried as anchors, and the least gain taken.
const ANCHORS: usize = 100;
const MIN_GAIN: usize = 10;

/// The longest tail some candidate adds past `seq`'s right end.
pub(super) fn best_gain(seq: &[u8], candidates: &[Kmers]) -> Option<Vec<u8>> {
    let mut best: Option<Vec<u8>> = None;
    for (other, map) in candidates.iter().flat_map(|c| c.strands.iter()) {
        if let Some(tail) = gain(seq, other, map) {
            if best.as_ref().is_none_or(|b| tail.len() > b.len()) {
                best = Some(tail);
            }
        }
    }
    best.filter(|t| t.len() >= MIN_GAIN)
}

fn gain(seq: &[u8], other: &[u8], map: &HashMap<Vec<u8>, Option<usize>>) -> Option<Vec<u8>> {
    let end = seq.len();
    if end < K + MIN_COMPARED {
        return None;
    }
    let anchor = (0..ANCHORS.min(end.saturating_sub(K) + 1)).find_map(|s| {
        let at = end - K - s;
        map.get(&seq[at..at + K])
            .copied()
            .flatten()
            .map(|j| (at, j))
    })?;
    // `other[x]` sits under `seq[x + shift]`; shift may be negative.
    let shift = anchor.0 as isize - anchor.1 as isize;
    let reach = other.len() as isize + shift;
    if reach < (end + MIN_GAIN) as isize {
        return None;
    }
    let from = (end.saturating_sub(WINDOW) as isize).max(shift).max(0) as usize;
    let compared = end - from;
    let same = (from..end)
        .filter(|&x| seq[x] == other[(x as isize - shift) as usize])
        .count();
    if compared < MIN_COMPARED || same * IDENTITY.1 < compared * IDENTITY.0 {
        return None;
    }
    Some(other[(end as isize - shift) as usize..].to_vec())
}
