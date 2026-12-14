//! Exact presence of a window in the original oriented reads.
use super::{rc, Reads};

pub(super) fn present(window: &[u8], reads: &Reads) -> bool {
    reads.seqs.iter().any(|read| {
        read.windows(window.len())
            .any(|candidate| candidate == window)
    })
}

pub(super) fn canonical(sequence: &[u8]) -> Vec<u8> {
    std::cmp::min(sequence.to_vec(), rc(sequence))
}
