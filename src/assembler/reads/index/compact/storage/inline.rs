use super::{layout, Hit, HitArena, HitIter};

impl HitArena {
    pub(in super::super::super) fn inline_word(&self, h: Hit) -> Option<usize> {
        match self {
            Self::Compact(_, bits) => Some(layout::pack(h, *bits) as usize),
            Self::Wide(_) => None,
        }
    }
    pub(in super::super::super) fn bucket(&self, start: usize, len: usize) -> HitIter<'_> {
        match self {
            Self::Compact(_, bits) if len == 0 => {
                HitIter::Single(Some(layout::unpack(start as u32, *bits)))
            }
            _ => self.range(start, len),
        }
    }
}
