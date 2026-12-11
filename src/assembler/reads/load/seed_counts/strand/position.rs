use super::K;

/// Fragment-relative position of a k-mer seen at `offset` in one mate of a
/// fragment with the given insert. The reflection around the fragment middle
/// makes both strand orientations of one physical position collide.
pub(super) fn position(offset: usize, insert: usize) -> u64 {
    let reflected = insert.saturating_sub(K + offset);
    offset.min(reflected) as u64
}
