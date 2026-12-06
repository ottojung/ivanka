//! Recover split paths when only ambiguous (not missing) exact placements
//! explain the loss of a subset of unique baseline witnesses.
use super::{relaxed_masks, rolling_canonical_kmers, support, Reads};
mod search;
mod shape;

pub(super) fn choose(seqs: &[Vec<u8>], reads: &Reads, eligible: &[bool]) -> Option<(usize, usize)> {
    let candidates = shape::pairs(seqs, eligible);
    if candidates.is_empty() {
        return None;
    }
    let masks = relaxed_masks(seqs, reads, eligible);
    let chosen = search::choose(seqs, &candidates, &masks)?;
    eprintln!("IVANKA_MOSAIC_SPLIT components={},{}", chosen.0, chosen.1);
    Some(chosen)
}
