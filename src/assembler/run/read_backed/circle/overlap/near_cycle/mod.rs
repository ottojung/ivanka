//! Conservative reopening of a long, imperfectly redundant extension.
use super::{breakpoint, seam, support, Reads, K};
#[cfg(test)]
mod bounds;
mod period;
mod rotation;
#[cfg(test)]
mod tests;

pub(in super::super) fn repair(
    sequence: &[u8],
    depth: &[u32],
    reads: &Reads,
) -> Option<(Vec<u8>, Vec<u32>)> {
    if reads.max_read_len < support::SPAN {
        return None;
    }
    let p = period::period(sequence)?;
    let core = &sequence[..p];
    if !seam::supported(core, |w| support::present(w, reads)) {
        return None;
    }
    let cut = breakpoint::locate(core, |w| support::present(w, reads))?;
    rotation::rotate(sequence, depth, p, cut, K)
}
