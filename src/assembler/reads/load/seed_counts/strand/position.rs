#[cfg(feature = "fragment-signature-experiment")]
use super::support::{Coordinates, COPY_CAP};
use super::K;

/// Fragment-relative position of a k-mer seen at `offset` in one mate of a
/// fragment with the given insert. The reflection around the fragment middle
/// makes both strand orientations of one physical position collide.
pub(super) fn position(offset: usize, insert: usize) -> u64 {
    let reflected = insert.saturating_sub(K + offset);
    offset.min(reflected) as u64
}

/// Fragment-relative coordinate of a k-mer. The signature experiment keys
/// copies by fragment signature instead, so every k-mer uses one coordinate.
pub(super) fn at(offset: usize, insert: usize) -> u64 {
    if cfg!(feature = "fragment-signature-experiment") {
        0
    } else {
        position(offset, insert)
    }
}
