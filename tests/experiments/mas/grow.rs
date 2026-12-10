use super::candidates::Candidate;
use super::end::extend_end;
use super::seq::rc;
use super::types::{Params, Record};
use std::collections::HashSet;

/// Witness counts before consensus filtering. Under anchor dedup the
/// candidate list already holds one witness per anchor locus, so `pairs`
/// and `anchors` coincide and `min_pairs` means distinct anchor loci.
#[derive(Clone, Copy, Debug, Default)]
pub(crate) struct Support {
    pub(crate) pairs: usize,
    pub(crate) seqs: usize,
    pub(crate) anchors: usize,
}

pub(crate) fn support_of(candidates: &[Candidate], pairs: &[(Vec<u8>, Vec<u8>)]) -> Support {
    let (mut seen_pairs, mut seen_seqs, mut seen_anchors) =
        (HashSet::new(), HashSet::new(), HashSet::new());
    for c in candidates {
        seen_pairs.insert(c.pair);
        seen_seqs.insert(&pairs[c.pair]);
        seen_anchors.insert(c.anchor);
    }
    Support {
        pairs: seen_pairs.len(),
        seqs: seen_seqs.len(),
        anchors: seen_anchors.len(),
    }
}

/// Grow one end of `seq` in place (left end via reverse complement),
/// recording the largest witness counts. Returns whether it grew.
pub(crate) fn grow(
    seq: &mut Vec<u8>,
    pairs: &[(Vec<u8>, Vec<u8>)],
    params: &Params,
    record: &mut Record,
    left: bool,
) -> bool {
    let oriented = if left { rc(seq) } else { seq.clone() };
    let (grown, support, cycle) = extend_end(&oriented, pairs, params);
    if grown.len() <= oriented.len() {
        return false;
    }
    if left {
        record.left_added += grown.len() - oriented.len();
        *seq = rc(&grown);
    } else {
        record.right_added += grown.len() - oriented.len();
        *seq = grown;
    }
    record.support = record.support.max(support.pairs);
    record.support_seqs = record.support_seqs.max(support.seqs);
    record.support_anchors = record.support_anchors.max(support.anchors);
    record.cycle_stopped |= cycle;
    true
}
