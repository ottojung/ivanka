//! Longest leading copy repeated far enough inside a contig.
use super::K;

const MIN_PREFIX: usize = 200;
const MIN_MIDDLE: usize = 1000;
const MIN_TAIL: usize = 200;

/// Returns `(copy length, internal offset)` for the longest leading copy that
/// leaves a middle and a tail, so the terminal junction can be judged.
pub(super) fn terminal_copy(sequence: &[u8]) -> Option<(usize, usize)> {
    if sequence.len() < MIN_PREFIX + MIN_MIDDLE + MIN_TAIL {
        return None;
    }
    let seed = &sequence[..K];
    let mut best: Option<(usize, usize)> = None;
    for offset in 1..=sequence.len() - K {
        if &sequence[offset..offset + K] != seed {
            continue;
        }
        let mut length = K;
        while offset + length < sequence.len()
            && length < offset
            && sequence[length] == sequence[offset + length]
        {
            length += 1;
        }
        if length >= MIN_PREFIX
            && offset >= length + MIN_MIDDLE
            && offset + length + MIN_TAIL <= sequence.len()
            && best.is_none_or(|(current, _)| length > current)
        {
            best = Some((length, offset));
        }
    }
    best
}
