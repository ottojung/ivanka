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
mod terminal;
#[cfg(test)]
mod test_junction;
#[cfg(test)]
mod test_variable;
#[cfg(test)]
mod tests;

use super::{encode, rc, Entry, Reads, K};
pub(super) use terminal::recover_entries;
pub(super) use terminal::terminal_prefix_trim;
const MAX_OVERLAP: usize = 512;
const MIN_OVERLAP: usize = 256;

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
    let overlap = overlap::length(sequence, MIN_OVERLAP, MAX_OVERLAP)?;
    let core = &sequence[..sequence.len() - overlap];
    if !seam::supported(core, |word| support::present(word, reads)) {
        return None;
    }
    let cut = breakpoint::locate(core, |word| support::present(word, reads))
        .or_else(|| breakpoint::dip(sequence, overlap, reads))?;
    rotate::at(sequence, depth, cut, overlap, K)
}
