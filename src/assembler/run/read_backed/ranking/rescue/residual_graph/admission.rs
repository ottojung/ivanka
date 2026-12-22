use super::support;
use std::collections::BTreeMap;
mod rank;

pub(super) fn choose(
    seqs: &[Vec<u8>],
    eligible: &[bool],
    masks: &[u16],
) -> Option<(Vec<usize>, Vec<usize>)> {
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
    let ranked = rank::ranked(seqs, eligible, &hist, placed);
    if ranked.is_empty() {
        return None;
    }
    let mut scaffolds: Vec<_> = (0..seqs.len())
        .filter(|&i| eligible[i] && counts[i] * 100 >= counts[0] * 95)
        .collect();
    scaffolds.sort_unstable_by_key(|&i| (std::cmp::Reverse(counts[i]), seqs[i].len(), i));
    scaffolds.truncate(2);
    Some((ranked, scaffolds))
}

#[cfg(test)]
mod tests;
