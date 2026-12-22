//! Multiplicity summary of radius-1 pair-prefix components.
use super::{AMPLIFIED_AT, DUP_FLOOR};

#[derive(Debug, Default, PartialEq, Eq)]
pub(crate) struct Summary {
    pub(crate) pairs: usize,
    pub(crate) distinct: usize,
    pub(crate) max_multiplicity: usize,
    pub(crate) dup5_pairs: usize,
}

impl Summary {
    pub(crate) fn amplified(&self) -> bool {
        self.max_multiplicity >= AMPLIFIED_AT
    }

    /// Fewer pairs than the amplification threshold cannot be amplified.
    pub(crate) fn low_depth(&self) -> bool {
        self.pairs < AMPLIFIED_AT
    }

    pub(crate) fn from_components(pairs: usize, components: impl Iterator<Item = usize>) -> Self {
        let sizes: Vec<usize> = components.collect();
        Self {
            pairs,
            distinct: sizes.len(),
            max_multiplicity: sizes.iter().copied().max().unwrap_or(0),
            dup5_pairs: sizes.into_iter().filter(|&n| n >= DUP_FLOOR).sum(),
        }
    }

    #[cfg(test)]
    pub(crate) fn dup5_fraction(&self) -> f64 {
        if self.pairs == 0 {
            0.0
        } else {
            self.dup5_pairs as f64 / self.pairs as f64
        }
    }
}
