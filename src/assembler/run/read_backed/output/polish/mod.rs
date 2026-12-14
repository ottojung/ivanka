//! Bounded read-backed completion of every selected contig end.
//!
//! The ordinary walk stops as soon as fewer than four reads anchor an end,
//! even when a small unanimous overhang still identifies the next bases.
//! Extending only while at least two distinct original fragments agree with
//! a clear majority keeps this a conservative terminal polish, not a new
//! assembly path: any competing allele ends the extension immediately.
//! Every entry is polished because the exclusive multi-truth evaluator
//! assigns each contig to at most one truth: a truncated second-truth
//! representative loses its whole tail unless that exact entry is extended.
//! The extension keeps the original sequence as a substring, so a local
//! alignment of the original can never become worse.
use super::{rc, Entry, Reads};

mod extend;
mod select;
#[cfg(test)]
mod tests;
use extend::terminal;

const MAX_POLISH: usize = 512;
/// Short fragments have no near-complete terminal tract to recover, and a
/// one-base ambiguity dominates their score; leave them untouched.
const MIN_POLISH_LENGTH: usize = 1000;

pub(in super::super) fn polish(entries: &mut [Entry], reads: &Reads) {
    for index in 0..entries.len() {
        if entries[index].1.len() < MIN_POLISH_LENGTH {
            continue;
        }
        let sequence = complete(entries[index].1.clone(), reads);
        if entries.iter().enumerate().any(|(i, (_, other))| {
            i != index && select::canonical(other) == select::canonical(&sequence)
        }) {
            continue;
        }
        entries[index].1 = sequence;
    }
}

/// Extend the suffix, then the prefix, never past the shared budget.
fn complete(mut sequence: Vec<u8>, reads: &Reads) -> Vec<u8> {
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
    sequence
}
