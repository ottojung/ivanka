use super::{layout, Hit, WideHit};
use std::slice;

pub(crate) enum HitIter<'a> {
    Single(Option<Hit>),
    Compact(slice::Iter<'a, u32>, u32),
    Wide(slice::Iter<'a, WideHit>),
}
impl Iterator for HitIter<'_> {
    type Item = Hit;
    fn next(&mut self) -> Option<Hit> {
        match self {
            Self::Single(h) => h.take(),
            Self::Compact(v, bits) => v.next().map(|&w| layout::unpack(w, *bits)),
            Self::Wide(v) => v.next().copied().map(Hit::from),
        }
    }
    fn size_hint(&self) -> (usize, Option<usize>) {
        let n = self.len();
        (n, Some(n))
    }
}
impl ExactSizeIterator for HitIter<'_> {
    fn len(&self) -> usize {
        match self {
            Self::Single(h) => usize::from(h.is_some()),
            Self::Compact(v, _) => v.len(),
            Self::Wide(v) => v.len(),
        }
    }
}
