use super::K;
use std::collections::{HashMap, HashSet};

const MASK: u64 = 3;

/// Junction-window k-mers indexed for exact and one-substitution matches.
pub(super) struct Alleles {
    exact: HashMap<u64, bool>,
    masked: HashMap<u64, Vec<u64>>,
}

impl Alleles {
    pub(super) fn new(left: &HashSet<u64>, right: &HashSet<u64>) -> Self {
        let mut exact = HashMap::new();
        exact.extend(left.iter().map(|&k| (k, false)));
        exact.extend(right.iter().map(|&k| (k, true)));
        let mut masked: HashMap<u64, Vec<u64>> = HashMap::new();
        for &k in exact.keys() {
            for p in 0..K {
                masked.entry(k & !(MASK << (2 * p))).or_default().push(k);
            }
        }
        Self { exact, masked }
    }

    /// Exact hit first, then one substituted base; the bool is the side.
    pub(super) fn classify(&self, k: u64) -> Option<(bool, bool)> {
        if let Some(&side) = self.exact.get(&k) {
            return Some((side, false));
        }
        for p in 0..K {
            for &cand in self
                .masked
                .get(&(k & !(MASK << (2 * p))))
                .into_iter()
                .flatten()
            {
                if one_base(cand, k) {
                    return Some((self.exact[&cand], true));
                }
            }
        }
        None
    }
}

fn one_base(a: u64, b: u64) -> bool {
    let x = a ^ b;
    let shift = x.trailing_zeros();
    x.count_ones() == 2 && shift.is_multiple_of(2) && (x >> shift) == MASK
}
