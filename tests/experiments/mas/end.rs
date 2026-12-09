use super::candidates::candidates;
use super::consensus::consensus;
use super::grow::{support_of, Support};
use super::types::Params;

/// Grow one end. Returns the new sequence, the largest witness support
/// seen at an accepted step, and whether the repeat guard truncated.
pub(crate) fn extend_end(
    seq: &[u8],
    pairs: &[(Vec<u8>, Vec<u8>)],
    params: &Params,
) -> (Vec<u8>, Support, bool) {
    let mut seq = seq.to_vec();
    let mut best = Support::default();
    let mut cycle_stopped = false;
    for _ in 0..params.max_step {
        let found = candidates(&seq, pairs, params);
        let support = support_of(&found, pairs);
        if support.pairs < params.min_pairs {
            break;
        }
        let (added, cycle) = consensus(&seq, &found, params);
        if added.is_empty() {
            break;
        }
        best.pairs = best.pairs.max(support.pairs);
        best.seqs = best.seqs.max(support.seqs);
        best.anchors = best.anchors.max(support.anchors);
        seq.extend_from_slice(&added);
        if cycle {
            cycle_stopped = true;
            break;
        }
    }
    (seq, best, cycle_stopped)
}
