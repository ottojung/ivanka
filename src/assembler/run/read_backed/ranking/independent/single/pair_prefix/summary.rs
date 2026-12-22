//! Multiplicity summary of exact 5' pair-prefix keys.
use super::{Key, AMPLIFIED_AT, DUP_FLOOR};
use std::collections::HashMap;

#[derive(Default)]
pub(crate) struct Support {
    pub(crate) pairs: usize,
    pub(crate) distinct: usize,
    pub(crate) max_multiplicity: usize,
    pub(crate) dup5_pairs: usize,
}

impl Support {
    pub(crate) fn amplified(&self) -> bool {
        self.max_multiplicity >= AMPLIFIED_AT
    }

    /// Fewer pairs than the amplification threshold cannot be amplified.
    pub(crate) fn low_depth(&self) -> bool {
        self.pairs < AMPLIFIED_AT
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

pub(crate) fn summarize(keys: impl Iterator<Item = Key>) -> Support {
    let mut counts = HashMap::<Key, usize>::new();
    let mut support = Support::default();
    for key in keys {
        support.pairs += 1;
        *counts.entry(key).or_default() += 1;
    }
    support.distinct = counts.len();
    support.max_multiplicity = counts.values().copied().max().unwrap_or(0);
    support.dup5_pairs = counts.values().filter(|&&n| n >= DUP_FLOOR).sum();
    support
}
