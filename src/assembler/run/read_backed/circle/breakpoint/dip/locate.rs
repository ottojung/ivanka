use super::coverage::coverage;
use super::index::Index;
use super::profile::profile;
use super::{encode, Reads, K};

/// Keep clear of the duplicated seam at both ends.
const SEAM_MARGIN: usize = 100;
/// Anchor offsets tried when placing one mate.
pub(super) const ANCHORS: usize = 12;
/// Window inspected for repeat ambiguity around a candidate cut.
const REPEAT_WINDOW: usize = 200;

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
    #[cfg(feature = "reopened-rotation-experiment")]
    let cut = super::rotation::choose(sequence, overlap, low, high, reads, cut);
    if cut >= size || repeat_dip(sequence, cut) {
        return None;
    }
    Some(cut)
}

pub(super) fn repeat_dip(sequence: &[u8], cut: usize) -> bool {
    let index = Index::new(sequence);
    let start = cut.min(sequence.len());
    let end = (start + REPEAT_WINDOW).min(sequence.len());
    if end <= start + K {
        return false;
    }
    let mut total = 0usize;
    let mut unique = 0usize;
    for position in start..=end - K {
        let Some(key) = encode(&sequence[position..position + K]) else {
            continue;
        };
        total += 1;
        if index
            .locations
            .get(&key)
            .is_some_and(|hits| hits.len() == 1)
        {
            unique += 1;
        }
    }
    total >= 20 && unique * 2 < total
}
