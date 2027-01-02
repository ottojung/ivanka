mod breakpoint;

mod overlap;
pub(super) fn repair_redundant(
    sequence: &[u8],
    depth: &[u32],
    reads: &Reads,
) -> Option<(Vec<u8>, Vec<u32>)> {
    overlap::repair_redundant(sequence, depth, reads)
}
mod rotate;
mod seam;
mod support;
#[cfg(feature = "closed-cycle-linearization-experiment")]
pub(crate) use terminal::linearize;
mod terminal;
#[cfg(test)]
mod test_junction;
#[cfg(test)]
mod test_variable;
#[cfg(test)]
mod tests;

use super::{encode, rc, Entry, Reads, K};
pub(super) use terminal::recover_entries;
const MAX_OVERLAP: usize = 512;
const MIN_OVERLAP: usize = 256;
/// Repair may open a terminal repeat longer than the rotation window: a
/// proviral HIV LTR is about 634 bp, and a repeat longer than every read and
/// fragment leaves no read-supported junction to place. The seam check and the
/// unchanged length guard below still bound when this path runs.
const MAX_REPAIR_OVERLAP: usize = 1024;

/// The contig closes on a duplicated terminal overlap, so it may be rotated.
pub(super) fn cyclic(sequence: &[u8]) -> bool {
    overlap::length(sequence, MIN_OVERLAP, MAX_OVERLAP).is_some()
}

/// Reopen a repeated closed path where original reads reject one adjacency.
pub(super) fn repair(sequence: &[u8], depth: &[u32], reads: &Reads) -> Option<(Vec<u8>, Vec<u32>)> {
    if sequence.len() < 2 * MAX_OVERLAP + 2500
        || depth.len() != sequence.len() - K + 1
        || reads.max_read_len < support::SPAN
    {
        return None;
    }
    let overlap = overlap::length(sequence, MIN_OVERLAP, MAX_REPAIR_OVERLAP)?;
    let core = &sequence[..sequence.len() - overlap];
    if !seam::supported(core, |word| support::present(word, reads)) {
        return None;
    }
    let cut = breakpoint::locate(core, |word| support::present(word, reads))
        .or_else(|| breakpoint::dip(sequence, overlap, reads))
        // A terminal repeat longer than any read or fragment (an HIV LTR, for
        // example) leaves no junction that reads reject. The walk then went
        // around the repeat onto its own start: keep the walked order and
        // drop only the duplicated overlap rather than report it twice.
        .unwrap_or_else(|| {
            eprintln!("IVANKA_CYCLE_OPENED_WITHOUT_JUNCTION overlap={overlap}");
            0
        });
    rotate::at(sequence, depth, cut, overlap, K)
}
