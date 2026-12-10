//! Exact pair-mask totals for one component. Counts are evidence, not a
//! likelihood: a mask means both mates are contained in the component.
pub(super) struct Counts {
    pub(super) exclusive: usize,
    pub(super) not_primary: usize,
    pub(super) total: usize,
}

impl Counts {
    pub(super) fn of(masks: &[u16], component: usize, primary: usize) -> Self {
        let bit = 1u16 << component;
        let primary_bit = 1u16 << primary;
        masks.iter().filter(|&&mask| mask & bit != 0).fold(
            Self {
                exclusive: 0,
                not_primary: 0,
                total: 0,
            },
            |mut acc, &mask| {
                acc.exclusive += usize::from(mask == bit);
                acc.not_primary += usize::from(mask & primary_bit == 0);
                acc.total += 1;
                acc
            },
        )
    }

    /// A peer must be better on specificity without giving up explanation.
    pub(super) fn dominates(&self, other: &Self) -> bool {
        self.exclusive > other.exclusive
            && self.not_primary >= other.not_primary
            && self.total >= other.total
    }

    pub(super) fn key(&self) -> (usize, usize, usize) {
        (self.exclusive, self.not_primary, self.total)
    }
}
