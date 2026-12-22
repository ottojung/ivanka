//! Multiplicity summary of exact 5' pair-prefix keys.
use super::{Key, AMPLIFIED_AT, DUP_FLOOR};
use std::collections::HashMap;

#[derive(Debug, Default, PartialEq, Eq)]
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

pub(crate) fn counts(keys: impl Iterator<Item = Key>) -> HashMap<Key, usize> {
    let mut counts = HashMap::new();
    for key in keys {
        *counts.entry(key).or_default() += 1;
    }
    counts
}

pub(crate) fn summarize_counts(counts: HashMap<Key, usize>) -> Support {
    Support {
        pairs: counts.values().sum(),
        distinct: counts.len(),
        max_multiplicity: counts.values().copied().max().unwrap_or(0),
        dup5_pairs: counts.values().filter(|&&n| n >= DUP_FLOOR).sum(),
    }
}

pub(crate) fn summarize(keys: impl Iterator<Item = Key>) -> Support {
    summarize_counts(counts(keys))
}
