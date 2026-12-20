use super::{rc, Entry, Reads};

mod consensus;
mod extend;
mod nest;
mod select;
#[cfg(test)]
mod tests;

use {extend::terminal, select::longest};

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
}

/// Complete one entry's ends from unanimous read overhangs, then keep it
/// only when it did not become an exact copy of another entry.
fn extend_entry(entries: &mut [Entry], index: usize, reads: &Reads) {
    let mut sequence = entries[index].1.clone();
    let mut budget = MAX_POLISH;
    while budget > 0 {
        let step = terminal(&sequence, reads, budget);
        if step.is_empty() {
            break;
        }
        budget -= step.len();
        sequence.extend_from_slice(&step);
    }
    let mut budget = MAX_POLISH;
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
    if !entries.iter().enumerate().any(|(i, (_, other))| {
        i != index && select::canonical(other) == select::canonical(&sequence)
    }) {
        entries[index].1 = sequence;
    }
}
