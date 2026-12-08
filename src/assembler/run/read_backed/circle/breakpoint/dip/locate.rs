use super::coverage::coverage;
use super::profile::profile;
use super::Reads;

/// Keep clear of the duplicated seam at both ends.
const SEAM_MARGIN: usize = 100;
/// Anchor offsets tried when placing one mate.
pub(super) const ANCHORS: usize = 12;

/// Center of the deepest interior fragment-coverage dip, in cut coordinates.
pub(crate) fn locate(sequence: &[u8], overlap: usize, reads: &Reads) -> Option<usize> {
    let length = sequence.len();
    let size = length.checked_sub(overlap)?;
    let margin = overlap + SEAM_MARGIN;
    if size < margin + 500 {
        return None;
    }
    let coverage = coverage(sequence, reads)?;
    let (low, high) = profile(&coverage, margin)?;
    let cut = (low + high) / 2;
    (cut < size).then_some(cut)
}
