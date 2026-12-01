use super::{evidence, rc, robust, Reads, CHUNK};
/// Do not grow past the removed overlap budget or through ambiguous anchors.
/// Every chunk is contiguous within an original observed read; no score or reference enters.
pub(super) fn recover(sequence: &mut Vec<u8>, reads: &Reads, mut budget: usize) {
    let original = sequence.len();
    for next in [
        evidence::next as fn(&[u8], &Reads) -> Option<[u8; CHUNK]>,
        robust::next,
    ] {
        for _ in 0..2 {
            while budget >= CHUNK {
                let Some(tail) = next(sequence, reads) else {
                    break;
                };
                sequence.extend_from_slice(&tail);
                budget -= CHUNK;
            }
            *sequence = rc(sequence);
        }
    }
    if sequence.len() != original {
        eprintln!(
            "IVANKA_REOPENED_TERMINAL_WITNESS added={}",
            sequence.len() - original
        );
    }
}
