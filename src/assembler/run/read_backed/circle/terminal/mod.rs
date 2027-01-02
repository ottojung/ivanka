//! Bounded terminal completion, only after an intact cycle reopening.
#[cfg(feature = "closed-cycle-linearization-experiment")]
mod closed;
#[cfg(feature = "closed-cycle-linearization-experiment")]
mod coverage;
mod evidence;
mod recovery;
mod robust;
#[cfg(test)]
mod tests;
use super::Entry;
#[cfg(feature = "closed-cycle-linearization-experiment")]
use super::{encode, support, K};
use super::{rc, Reads};
#[cfg(feature = "closed-cycle-linearization-experiment")]
pub(crate) use closed::linearize;
use recovery::recover;
const CHUNK: usize = 16;

pub(in super::super) fn recover_entries(
    mut entries: Vec<Entry>,
    repaired: bool,
    sequence: &[u8],
    reads: &Reads,
    native_len: usize,
) -> Vec<Entry> {
    if repaired
        && entries.len() == 1
        && entries[0].1 == sequence
        && sequence.iter().all(|b| b"ACGT".contains(b))
    {
        recover(
            &mut entries[0].1,
            reads,
            native_len.saturating_sub(sequence.len()),
        );
        let added = entries[0].1.len().saturating_sub(sequence.len());
        if added > 0 {
            eprintln!("IVANKA_REOPENED_TERMINAL_WITNESS added={added}");
        }
        let length = entries[0].1.len();
        if let Some((name, _)) = entries[0].0.rsplit_once(" len=") {
            entries[0].0 = format!("{name} len={length}");
        }
    }
    entries
}

/// Independently witnessed terminal extension length of a reopened rotation.
#[cfg(feature = "reopened-rotation-experiment")]
pub(in super::super) fn witness(sequence: &mut Vec<u8>, reads: &Reads, budget: usize) -> usize {
    recover(sequence, reads, budget)
}
