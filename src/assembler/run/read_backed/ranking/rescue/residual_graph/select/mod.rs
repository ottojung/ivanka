use super::{paths::Candidate, rolling_canonical_kmers, support};
use std::collections::BTreeMap;
use support::Fit;
mod fit;
mod gate;

pub(super) fn choose(seqs: &[&[u8]], paths: &[Candidate], masks: &[u64]) -> Option<(usize, usize)> {
    let n = seqs.len() - paths.len();
    let total = masks.len();
    let placed = masks.iter().filter(|&&m| m != 0).count();
    let baseline = masks.iter().filter(|&&m| m & 1 != 0).count();
    if baseline == 0 || placed * 2 < total {
        return None;
    }
    let mut hist = BTreeMap::new();
    for &m in masks {
        *hist.entry(m).or_insert(0usize) += 1;
    }
    let hist: Vec<_> = hist.into_iter().collect();
    let mut best = None;
    for (j, path) in paths.iter().enumerate() {
        let b = n + j;
        for a in 0..n {
            if path.scaffolds & (1 << a) == 0 {
                continue;
            }
            let (x, y) = (seqs[a].len(), seqs[b].len());
            if x.min(y) * 5 < x.max(y) * 4 {
                continue;
            }
            let f = fit::fit(&hist, a, b);
            if !fit::accepted(&f, placed, total, baseline, a == 0) {
                continue;
            }
            if !gate::distinct(seqs[a], seqs[b]) {
                continue;
            }
            let key = (f.union, f.smaller, std::cmp::Reverse(x + y));
            let key = (key, std::cmp::Reverse(a), std::cmp::Reverse(b));
            if best.is_none_or(|old| key > old) {
                best = Some(key);
            }
        }
    }
    best.map(|(_, std::cmp::Reverse(a), std::cmp::Reverse(b))| (a, b))
}

#[cfg(test)]
mod tests;
