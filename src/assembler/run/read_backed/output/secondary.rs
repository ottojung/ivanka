//! Apply the same exact-cycle evidence as the primary selection.
use super::{circle, primary::entries, Entry, Reads};

pub(in super::super) fn repair_secondary(
    index: usize,
    original: &[u8],
    depth: &[u32],
    reads: &Reads,
) -> Option<Entry> {
    if let Some((sequence, repaired_depth)) = circle::repair(original, depth, reads) {
        let trim = circle::terminal_prefix_trim(&sequence, reads);
        let mut candidate = entries(
            index,
            &sequence,
            &repaired_depth,
            reads,
            original.len(),
            true,
            false,
        );
        if candidate.len() == 1 && candidate[0].1.len() + trim >= sequence.len() {
            return candidate.pop();
        }
    }
    if let Some((sequence, repaired_depth)) = circle::repair_redundant(original, depth, reads) {
        let trim = circle::terminal_prefix_trim(&sequence, reads);
        let mut candidate = entries(
            index,
            &sequence,
            &repaired_depth,
            reads,
            original.len(),
            true,
            true,
        );
        if candidate.len() == 1 && candidate[0].1.len() + trim >= sequence.len() + 256 {
            return candidate.pop();
        }
    }
    None
}

#[cfg(test)]
mod tests;
