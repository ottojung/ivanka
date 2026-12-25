use std::collections::HashSet;

pub(super) const CAP: usize = 4;
pub(super) const MIN_LENGTH: usize = 500;
pub(super) type Variant = (Vec<u8>, usize);
const MAX_JACCARD_PERCENT: usize = 95;

pub(super) fn similar(a: &HashSet<u64>, b: &HashSet<u64>) -> bool {
    let shared = a.intersection(b).count();
    shared * 100 >= (a.len() + b.len() - shared) * MAX_JACCARD_PERCENT
}

pub(super) fn canonical(seq: &[u8]) -> Vec<u8> {
    let reversed = super::super::super::rc(seq);
    if seq <= reversed.as_slice() {
        seq.to_vec()
    } else {
        reversed
    }
}
