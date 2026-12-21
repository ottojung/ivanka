use super::{evidence, rc, robust, Reads, CHUNK};
/// Do not grow past the removed overlap budget or through ambiguous anchors.
/// Every chunk is contiguous within an original observed read; no score or reference enters.
type TerminalMethod = fn(&[u8], &Reads) -> Option<[u8; CHUNK]>;

pub(super) fn recover(sequence: &mut Vec<u8>, reads: &Reads, mut budget: usize) -> usize {
    let original = sequence.len();
    let methods: [TerminalMethod; 3] = [
        evidence::next as fn(&[u8], &Reads) -> Option<[u8; CHUNK]>,
        robust::next,
        robust::paired_next,
    ];
    for next in methods {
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
    sequence.len() - original
}
