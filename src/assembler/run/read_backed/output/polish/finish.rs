use super::extend::terminal;
use super::{rc, Reads};

/// Extend both ends while the conservative terminal rule accepts a base,
/// spending at most `max` bases per end.
pub(super) fn complete(mut sequence: Vec<u8>, reads: &Reads, max: usize) -> Vec<u8> {
    let mut budget = max;
    while budget > 0 {
        let step = terminal(&sequence, reads, budget);
        if step.is_empty() {
            break;
        }
        budget -= step.len();
        sequence.extend_from_slice(&step);
    }
    let mut budget = max;
    while budget > 0 {
        let prefix = sequence[..sequence.len().min(reads.max_read_len)].to_vec();
        let step = rc(&terminal(&rc(&prefix), reads, budget));
        if step.is_empty() {
            break;
        }
        budget -= step.len();
        let mut joined = step;
        joined.append(&mut sequence);
        sequence = joined;
    }
    sequence
}
