//! Sequencing-error-tolerant whole-window support for terminal junctions.
use super::{encode, support, Reads, K};
/// Two edits over the 100 nt junction window is a 2% error budget. It
/// covers one substitution or one indel (or both) in a true spanning read,
/// while a coincidental match still needs at least 98% identity.
pub(super) const MAX_EDITS: usize = 2;
const CANDIDATE_LIMIT: usize = 256;

pub(super) fn present(window: &[u8], reads: &Reads) -> bool {
    if support::present(window, reads) {
        return true;
    }
    if window.len() < K {
        return false;
    }
    let mut budget = CANDIDATE_LIMIT;
    for offset in 0..=window.len() - K {
        let Some(anchor) = encode(&window[offset..offset + K]) else {
            continue;
        };
        let Some(hits) = reads.index.get(&anchor) else {
            continue;
        };
        for hit in hits {
            let Some(start) = usize::from(hit.pos).checked_sub(offset) else {
                continue;
            };
            if budget == 0 {
                return false;
            }
            budget -= 1;
            if super::bounded::within(window, &reads.seqs[hit.read as usize], start) {
                return true;
            }
        }
    }
    false
}
