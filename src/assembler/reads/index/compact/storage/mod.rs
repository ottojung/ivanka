use super::Hit;
mod inline;
mod iter;
mod layout;
mod wide;
pub(crate) use iter::HitIter;
pub(super) use layout::Layout;
use wide::WideHit;

pub(super) enum HitArena {
    Compact(Vec<u32>, u32),
    Wide(Vec<WideHit>),
}
impl Default for HitArena {
    fn default() -> Self {
        Self::Wide(Vec::new())
    }
}
impl HitArena {
    pub(in super::super) fn new(total: usize, layout: Layout) -> Self {
        match layout {
            Layout::Compact(bits) => Self::Compact(vec![0; total], bits),
            Layout::Wide => Self::Wide(vec![WideHit::default(); total]),
        }
    }
    pub(in super::super) fn set(&mut self, i: usize, h: Hit) {
        match self {
            Self::Compact(v, bits) => v[i] = layout::pack(h, *bits),
            Self::Wide(v) => v[i] = WideHit::from(h),
        }
    }
    pub(in super::super) fn range(&self, start: usize, len: usize) -> HitIter<'_> {
        match self {
            Self::Compact(v, bits) => HitIter::Compact(v[start..start + len].iter(), *bits),
            Self::Wide(v) => HitIter::Wide(v[start..start + len].iter()),
        }
    }
}
#[cfg(test)]
mod tests;
