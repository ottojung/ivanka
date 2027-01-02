//! Linearize a closed walk that carries no duplicated terminal overlap.
//!
//! When extension returns to its own start and stops at a coverage gap, the
//! emitted sequence is a rotation of the circular molecule: the unsupported
//! seam is internal, so `repair`, which needs a terminal overlap, cannot see
//! it. A single original read spanning the end-start junction still proves
//! the ends adjacent, and sampled read support exposes the seam as the
//! deepest interior dip. Rotating the walk there reports one contiguous
//! linear path instead of two flanks joined in the middle.

use super::coverage;
use super::{support, Reads};

pub(crate) fn linearize(sequence: &[u8], reads: &Reads) -> Option<Vec<u8>> {
    if reads.max_read_len < support::SPAN {
        return None;
    }
    let half = support::SPAN / 2;
    if sequence.len() < 2 * half + 500 {
        return None;
    }
    let junction = [
        &sequence[sequence.len() - half..],
        &sequence[..support::SPAN - half],
    ]
    .concat();
    if !support::present(&junction, reads) {
        return None;
    }
    let cut = coverage::seam(sequence, reads)?;
    let mut linear = Vec::with_capacity(sequence.len());
    linear.extend_from_slice(&sequence[cut..]);
    linear.extend_from_slice(&sequence[..cut]);
    Some(linear)
}
