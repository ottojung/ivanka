use super::rc;

pub(super) fn canonical(seq: &[u8]) -> Vec<u8> {
    let reversed = rc(seq);
    if seq <= reversed.as_slice() {
        seq.to_vec()
    } else {
        reversed
    }
}
