use super::support;
use std::collections::BTreeMap;

// The source is only a seed pre-screen: the generated residual path must later
// explain 90% of placed pairs, so a lower union floor only widens the ranked
// source set; the 5% novelty floor stays because it is the residual evidence.
#[cfg(feature = "residual-wide-source-admission-experiment")]
const UNION_PERCENT: usize = 50;
#[cfg(not(feature = "residual-wide-source-admission-experiment"))]
const UNION_PERCENT: usize = 85;

pub(super) fn choose(
    seqs: &[Vec<u8>],
    eligible: &[bool],
    masks: &[u16],
) -> Option<(usize, Vec<usize>)> {
    // Exact placement rates fall with read error; measure every explained
    // share over pairs that place on some path, never over all pairs.
    let placed = masks.iter().filter(|&&m| m != 0).count();
    if placed == 0 {
        return None;
    }
    let mut hist = BTreeMap::new();
    let mut counts = vec![0usize; seqs.len()];
    for &m in masks {
        *hist.entry(m).or_insert(0usize) += 1;
        for (i, n) in counts.iter_mut().enumerate() {
            *n += usize::from(m & (1 << i) != 0);
        }
    }
    if counts[0] == 0 {
        return None;
    }
    let hist: Vec<_> = hist.into_iter().collect();
    // The seed source only pre-screens: the residual path itself must later
    // explain 90% of placed pairs, so the source may explain somewhat less.
    let alt =
        (1..seqs.len())
            .filter(|&i| {
                eligible[i]
                    && seqs[i].len().min(seqs[0].len()) * 5 >= seqs[i].len().max(seqs[0].len()) * 4
            })
            .filter_map(|i| {
                let f = support::fit(&hist, 0, i);
                (f.union * 100 >= placed * UNION_PERCENT && f.novel * 100 >= placed * 5)
                    .then_some((f.novel, f.union, std::cmp::Reverse(i)))
            })
            .max()?
            .2
             .0;
    let mut scaffolds: Vec<_> = (0..seqs.len())
        .filter(|&i| eligible[i] && counts[i] * 100 >= counts[0] * 95)
        .collect();
    scaffolds.sort_unstable_by_key(|&i| (std::cmp::Reverse(counts[i]), seqs[i].len(), i));
    scaffolds.truncate(2);
    Some((alt, scaffolds))
}

#[cfg(test)]
mod tests;
