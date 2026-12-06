use super::Hit;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(in super::super) enum Layout {
    Compact(u32),
    Wide,
}
impl Layout {
    pub(in super::super::super) fn for_reads(seqs: &[Vec<u8>], k: usize) -> Self {
        let max_pos = seqs
            .iter()
            .filter(|s| s.len() <= u16::MAX as usize)
            .map(|s| s.len().saturating_sub(k))
            .max()
            .unwrap_or(0);
        Self::for_bounds(seqs.len().saturating_sub(1), max_pos)
    }
    pub(super) fn for_bounds(max_id: usize, max_pos: usize) -> Self {
        let pos_bits = (usize::BITS - max_pos.leading_zeros()).max(1);
        let id_bits = usize::BITS - max_id.leading_zeros();
        if pos_bits <= 16 && id_bits + pos_bits <= 32 {
            Self::Compact(pos_bits)
        } else {
            Self::Wide
        }
    }
}
pub(super) fn pack(h: Hit, bits: u32) -> u32 {
    debug_assert!(u32::from(h.pos) < 1 << bits);
    debug_assert!(h.read <= u32::MAX >> bits);
    (h.read << bits) | u32::from(h.pos)
}
pub(super) fn unpack(word: u32, bits: u32) -> Hit {
    Hit {
        read: word >> bits,
        pos: (word & ((1 << bits) - 1)) as u16,
    }
}
