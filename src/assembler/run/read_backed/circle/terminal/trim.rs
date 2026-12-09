use super::{support, tolerant, Reads, K};
const MIN_PREFIX: usize = 200;
const MIN_MIDDLE: usize = 1000;
const MIN_TAIL: usize = 200;
const WINDOW: usize = 100;
const FLANK: usize = WINDOW / 2;
pub(crate) fn terminal_prefix_trim(sequence: &[u8], reads: &Reads) -> usize {
    if sequence.len() < MIN_PREFIX + MIN_MIDDLE + MIN_TAIL + K || reads.max_read_len < WINDOW {
        return 0;
    }
    let seed = &sequence[..K];
    let mut best: Option<(usize, usize)> = None;
    let mut offset = 1usize;
    while offset + K <= sequence.len() {
        if &sequence[offset..offset + K] == seed {
            let mut length = K;
            while offset + length < sequence.len() && length < offset {
                if sequence[length] != sequence[offset + length] {
                    break;
                }
                length += 1;
            }
            if length >= MIN_PREFIX && offset >= length + MIN_MIDDLE {
                if offset + length + MIN_TAIL <= sequence.len() {
                    if best.is_none_or(|(current, _)| length > current) {
                        best = Some((length, offset));
                    }
                }
            }
        }
        offset += 1;
    }
    let Some((length, offset)) = best else {
        return 0;
    };
    if tolerant::present(&sequence[length - FLANK..length + FLANK], reads) {
        return 0;
    }
    if !support::present(&sequence[offset - FLANK..offset + FLANK], reads) {
        return 0;
    }
    if !support::present(
        &sequence[offset + length - FLANK..offset + length + FLANK],
        reads,
    ) {
        return 0;
    }
    length
}
