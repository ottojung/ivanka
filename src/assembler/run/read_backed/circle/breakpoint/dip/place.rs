use super::index::Index;
use super::locate::ANCHORS;
use super::K;

/// More hits than this at one anchor cannot be a unique placement.
const MAX_HITS: usize = 64;

/// Every exact-anchor placement of one oriented read as (start, forward).
/// Returns false when a repeat makes the placement ambiguous by count.
pub(super) fn placements(
    index: &Index<'_>,
    read: &[u8],
    forward: bool,
    out: &mut Vec<(usize, bool)>,
) -> bool {
    let Some(last) = read.len().checked_sub(K) else {
        return false;
    };
    if read.len() > index.sequence.len() {
        return false;
    }
    for offset in 0..=last.min(ANCHORS - 1) {
        let Some(key) = super::encode(&read[offset..offset + K]) else {
            continue;
        };
        let hits = index.locations.get(&key).map(Vec::as_slice).unwrap_or(&[]);
        if hits.len() > MAX_HITS {
            return false;
        }
        let matching = hits
            .iter()
            .filter_map(|&position| position.checked_sub(offset));
        for start in matching.filter(|&start| start + read.len() <= index.sequence.len()) {
            out.push((start, forward));
        }
    }
    true
}

/// All placements of one mate, trying both indexed orientations.
/// Returns false when a repeat makes the mate ambiguous.
pub(super) fn mate(
    index: &Index<'_>,
    forward: &[u8],
    reverse: &[u8],
    out: &mut Vec<(usize, bool)>,
) -> bool {
    out.clear();
    let mut one = Vec::new();
    let mut reliable = placements(index, forward, true, &mut one);
    out.extend_from_slice(&one);
    reliable &= placements(index, reverse, false, &mut one);
    out.extend_from_slice(&one);
    out.sort_unstable();
    out.dedup();
    reliable
}
