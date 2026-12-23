//! Anchored read extension across a repeated terminal prefix.
//!
//! A fixed window centred on the junction needs read bases on both sides.
//! Near a linear truth origin that is impossible by construction, even when
//! the junction is real, so absence alone cannot justify dropping a copy.
//! Here original reads are anchored in the middle (always past the junction)
//! and the observed left continuation is compared with the claimed prefix:
//! a match keeps the copy, a mismatch drops it, and no testimony keeps it.
use super::{rc, Reads, K};
mod trim;
pub(super) use trim::terminal_trim;
#[cfg(test)]
mod tests;
mod witness;
const MIN_PREFIX: usize = 200;
const MIN_MIDDLE: usize = 1000;
const MIN_TAIL: usize = 200;
const QUERY: usize = 100;

fn longest_prefix_repeat(sequence: &[u8]) -> Option<usize> {
    if sequence.len() < MIN_PREFIX + MIN_MIDDLE + MIN_TAIL + K {
        return None;
    }
    let seed = &sequence[..K];
    let mut best: Option<(usize, usize)> = None;
    for offset in 1..sequence.len() - K + 1 {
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
    best.map(|(length, _)| length)
}

/// Length to drop from the front, or zero when reads support the claimed
/// prefix-to-middle adjacency or cannot testify.
fn trim_length(sequence: &[u8], reads: &Reads) -> usize {
    let Some(cut) = longest_prefix_repeat(sequence) else {
        return 0;
    };
    let query = rc(&sequence[cut..cut + QUERY]);
    match witness::support(&query, &rc(&sequence[..cut]), reads) {
        Some(false) => cut,
        _ => 0,
    }
}
