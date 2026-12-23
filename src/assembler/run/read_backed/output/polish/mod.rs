use super::{rc, Entry, KmerCounts, Reads, K};

mod consensus;
mod extend;
mod nest;
mod select;
#[cfg(feature = "terminal-extension-witness-experiment")]
mod terminal_extension;
#[cfg(test)]
mod tests;

use {extend::left, extend::right, select::longest};

const MAX_POLISH: usize = 512;
/// Short fragments have no near-complete terminal tract to recover, and a
/// one-base ambiguity dominates their score; leave them untouched.
const MIN_POLISH_LENGTH: usize = 1000;

pub(in super::super) fn polish(entries: &mut [Entry], reads: &Reads) {
    let Some(dominant) = longest(entries) else {
        return;
    };
    for index in 0..entries.len() {
        if entries[index].1.len() >= MIN_POLISH_LENGTH {
            extend_entry(entries, index, reads);
        }
    }
    nest::nest(entries, dominant);
    #[cfg(feature = "terminal-extension-witness-experiment")]
    terminal_extension::terminal_trim(entries, reads);
}

/// Complete one entry's ends from unanimous read overhangs, then keep it
/// only when it did not become an exact copy of another entry.
fn extend_entry(entries: &mut [Entry], index: usize, reads: &Reads) {
    let mut sequence = entries[index].1.clone();
    // Alternate single steps at the two ends: once both ends are complete, a
    // terminal repeat occurs twice in the contig, and reads that overlap only
    // one copy can no longer carry an end around into the other one.
    let (mut right_budget, mut left_budget) = (MAX_POLISH, MAX_POLISH);
    loop {
        let step = right(&sequence, reads, right_budget);
        right_budget -= step.len();
        let grew = !step.is_empty();
        sequence.extend_from_slice(&step);
        let mut step = left(&sequence, reads, left_budget);
        left_budget -= step.len();
        if step.is_empty() && !grew {
            break;
        }
        step.append(&mut sequence);
        sequence = step;
    }
    if !entries.iter().enumerate().any(|(i, (_, other))| {
        i != index && select::canonical(other) == select::canonical(&sequence)
    }) {
        entries[index].1 = sequence;
    }
}
