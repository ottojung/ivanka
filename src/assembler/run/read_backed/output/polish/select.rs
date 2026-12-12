use super::{rc, Entry};

pub(super) fn canonical(seq: &[u8]) -> Vec<u8> {
    let reversed = rc(seq);
    if seq <= reversed.as_slice() {
        seq.to_vec()
    } else {
        reversed
    }
}

pub(super) fn longest(entries: &[Entry]) -> Option<usize> {
    entries
        .iter()
        .enumerate()
        .max_by_key(|(i, (_, sequence))| (sequence.len(), std::cmp::Reverse(*i)))
        .map(|(i, _)| i)
}
