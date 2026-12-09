use super::grow::grow;
use super::seq::{dedup_pairs, Dedup};
use super::types::{Params, Record};

/// Extend both ends until no guarded step adds a base or the total cap
/// is hit. With `Dedup::Anchor` each step needs `min_pairs` distinct
/// anchor loci (MAS3: at least three), which a PCR jackpot cannot supply.
pub(crate) fn extend_contig(
    parent: &[u8],
    pairs: &[(Vec<u8>, Vec<u8>)],
    params: &Params,
) -> (Vec<u8>, Record) {
    let collapsed;
    let pairs = match params.dedup {
        Dedup::Pair => {
            collapsed = dedup_pairs(pairs);
            &collapsed[..]
        }
        _ => pairs,
    };
    let mut seq = parent.to_vec();
    let mut record = Record {
        right_added: 0,
        left_added: 0,
        support: 0,
        support_seqs: 0,
        support_anchors: 0,
        cycle_stopped: false,
    };
    while record.right_added + record.left_added < params.max_total {
        let right = grow(&mut seq, pairs, params, &mut record, false);
        let left = grow(&mut seq, pairs, params, &mut record, true);
        if !right && !left {
            break;
        }
    }
    (seq, record)
}
