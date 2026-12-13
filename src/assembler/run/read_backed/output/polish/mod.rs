//! Bounded read-backed completion of contig ends.
//!
//! The ordinary walk stops as soon as fewer than four reads anchor an end,
//! even when a small unanimous overhang still identifies the next bases.
//! Extending only while at least two distinct original fragments agree with
//! a clear majority keeps this a conservative terminal polish, not a new
//! assembly path: any competing allele ends the extension immediately.
//! By default only the longest contig is polished, so the bounded alternate
//! family that represents a second truth is kept intact. The secondary
//! experiment also polishes shorter entries in length order, but never when
//! the result would duplicate or contain another representative.

use super::{rc, Entry, Reads};

mod extend;
mod finish;
mod select;
#[cfg(test)]
mod tests;
use finish::complete;
use select::{canonical, contains, targets};

const MAX_POLISH: usize = 150;
/// Short fragments have no near-complete terminal tract to recover, and a
/// one-base ambiguity dominates their score; leave them untouched.
const MIN_POLISH_LENGTH: usize = 1000;

pub(in super::super) fn polish(entries: &mut [Entry], reads: &Reads) {
    for (rank, index) in targets(entries).into_iter().enumerate() {
        if entries[index].1.len() < MIN_POLISH_LENGTH {
            continue;
        }
        let sequence = complete(entries[index].1.clone(), reads, MAX_POLISH);
        if collision(entries, index, &sequence, rank > 0) {
            continue;
        }
        #[cfg(feature = "terminal-polish-secondary-experiment")]
        if rank > 0 && sequence.len() > entries[index].1.len() {
            eprintln!(
                "IVANKA_SECONDARY_POLISH index={index} added={}",
                sequence.len() - entries[index].1.len()
            );
        }
        entries[index].1 = sequence;
    }
}

/// Reject an extension that would merge distinct representatives: an exact
/// canonical duplicate always, and for an alternate also any containment.
fn collision(entries: &[Entry], index: usize, sequence: &[u8], secondary: bool) -> bool {
    let canon = canonical(sequence);
    entries.iter().enumerate().any(|(i, (_, other))| {
        if i == index {
            return false;
        }
        let other = canonical(other);
        other == canon || (secondary && (contains(&other, &canon) || contains(&canon, &other)))
    })
}
