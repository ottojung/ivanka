use super::rolling_canonical_kmers;
use std::collections::{BTreeMap, HashSet};

#[derive(Default)]
pub(super) struct Fit {
    pub(super) union: usize,
    pub(super) smaller: usize,
    pub(super) novel: usize,
    pub(super) lost: usize,
}

/// A rebuilt pair explains 85% of the placed pairs and adds 5% that are new.
pub(super) fn admitted(f: &Fit, placed: usize) -> bool {
    f.union * 100 >= placed * 85 && f.novel * 100 >= placed * 5
}

pub(super) fn histogram(masks: &[u16]) -> Vec<(u16, usize)> {
    let mut hist = BTreeMap::new();
    for &m in masks {
        *hist.entry(m).or_insert(0usize) += 1;
    }
    hist.into_iter().collect()
}

pub(super) fn fit(hist: &[(u16, usize)], a: usize, b: usize) -> Fit {
    let (x, y) = (1u16 << a, 1u16 << b);
    let mut f = Fit::default();
    let (mut ax, mut by) = (0, 0);
    for &(mask, n) in hist {
        let subset = mask & (x | y);
        f.union += usize::from(subset != 0) * n;
        ax += usize::from(subset == x) * n;
        by += usize::from(subset == y) * n;
        f.novel += usize::from(subset != 0 && mask & 1 == 0) * n;
        f.lost += usize::from(subset == 0 && mask & 1 != 0) * n;
    }
    f.smaller = ax.min(by);
    f
}

// Replacing the established path requires a 25% net gain in its explained
// pair count. Augmentation and explicit mosaic splitting are separate.
pub(super) fn novel(f: &Fit, total: usize, baseline: usize, retain: bool) -> bool {
    f.lost * 100 <= total * 2
        && f.novel * 100 >= total * 5
        && (retain || f.union * 4 >= baseline * 5)
}

pub(super) fn overlap(a: &[u8], b: &[u8]) -> bool {
    let x: HashSet<_> = rolling_canonical_kmers(a).collect();
    let y: HashSet<_> = rolling_canonical_kmers(b).collect();
    let n = x.intersection(&y).count();
    n * 10 >= x.len().max(y.len())
}

pub(super) fn split(base: &[u8], a: &[u8], b: &[u8]) -> bool {
    base.len() * 2 >= a.len().max(b.len()) * 3
        && (a.len() + b.len()) * 100 <= base.len() * 115
        && overlap(a, b)
}
