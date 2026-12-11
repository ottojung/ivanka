use super::K;

/// Fragment-relative position of a k-mer seen at `offset` in one mate of a
/// fragment with the given insert. The reflection around the fragment middle
/// makes both strand orientations of one physical position collide.
pub(super) fn position(offset: usize, insert: usize) -> u64 {
    let reflected = insert.saturating_sub(K + offset);
    offset.min(reflected) as u64
}

/// One observation's coordinate: the strand-invariant fragment position when
/// the pair geometry is decidable, otherwise the ordinary read placement so
/// undecidable pairs keep their prior meaning.
pub(super) fn coordinate(mate: u64, offset: usize, insert: Option<usize>) -> u64 {
    match insert {
        Some(insert) => position(offset, insert),
        None => (1 << 63) | (mate << 32) | offset as u64,
    }
}
