//! Choose a reopening point for a repeat-collapsed cycle.
//!
//! A junction unsupported by any read is preferred when one exists. An
//! LTR-like join is supported by reads that match the other repeat copy, so
//! fragment coverage selects the reopening point instead.
mod dip;
mod locate;
mod refine;
#[cfg(test)]
mod refine_tests;
use super::support::SPAN;
use super::{encode, Reads, K};
pub(super) use locate::locate;

/// Coverage-dip reopening point of an overlapped cycle, sharpened to a
/// nearby read-rejected seam when there is exactly one.
pub(super) fn dip(sequence: &[u8], overlap: usize, reads: &Reads) -> Option<usize> {
    let cut = dip::locate(sequence, overlap, reads)?;
    let core = &sequence[..sequence.len() - overlap];
    Some(refine::refine(core, cut, |word| {
        super::support::present(word, reads)
    }))
}
