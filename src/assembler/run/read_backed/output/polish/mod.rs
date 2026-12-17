//! Bounded read-backed completion of the dominant contig end.
//!
//! The ordinary walk stops as soon as fewer than four reads anchor an end,
//! even when a small unanimous overhang still identifies the next bases.
//! Extending only while at least two distinct original fragments agree with
//! a clear majority keeps this a conservative terminal polish, not a new
//! assembly path: any competing allele ends the extension immediately.
//! Only the longest contig is polished, and never into an existing entry,
//! so the bounded alternate family that represents a second truth is kept;
//! each alternate is then nested strictly inside it (see the nest module).
use super::{rc, Entry, Reads};

mod extend;
mod nest;
mod select;
#[cfg(test)]
mod tests;
use extend::terminal;
use select::longest;

const MAX_POLISH: usize = 150;
/// Short fragments have no near-complete terminal tract to recover, and a
/// one-base ambiguity dominates their score; leave them untouched.
const MIN_POLISH_LENGTH: usize = 1000;

pub(in super::super) fn polish(entries: &mut [Entry], reads: &Reads) {
    let Some(index) = longest(entries) else {
        return;
    };
    if entries[index].1.len() < MIN_POLISH_LENGTH {
        return;
    }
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
    nest::nest(entries, index);
}
