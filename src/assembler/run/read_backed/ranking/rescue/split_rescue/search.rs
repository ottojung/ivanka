use super::support;
use std::collections::BTreeMap;

pub(super) fn choose(
    seqs: &[Vec<u8>],
    candidates: &[(usize, usize)],
    masks: &[(u16, u16)],
) -> Option<(usize, usize)> {
    let total = masks.len();
    let placed = masks.iter().filter(|&&(m, _)| m != 0).count();
    let baseline = masks.iter().filter(|&&(m, _)| m & 1 != 0).count();
    if baseline == 0 || placed * 2 < total {
        return None;
    }
    let mut hist = BTreeMap::new();
    for &m in masks {
        *hist.entry(m).or_insert(0usize) += 1;
    }
    let hist: Vec<_> = hist.into_iter().collect();
    let unique: Vec<_> = hist.iter().map(|&((m, _), n)| (m, n)).collect();
    let mut best = None;
    for &(a, b) in candidates {
        let fit = support::fit(&unique, a, b);
        if fit.union * 100 < placed * 90 || fit.smaller * 100 < total * 10 {
            continue;
        }
        let bits = (1u16 << a) | (1u16 << b);
        let lost: usize = hist
            .iter()
            .filter(|&&((m, r), _)| m & 1 != 0 && r & bits == 0)
            .map(|&(_, n)| n)
            .sum();
        if lost * 100 > baseline * 5 {
            continue;
        }
        let key = (
            fit.union,
            fit.smaller,
            std::cmp::Reverse(seqs[a].len() + seqs[b].len()),
            std::cmp::Reverse(a),
            std::cmp::Reverse(b),
        );
        if best.is_none_or(|old| key > old) {
            best = Some(key);
        }
    }
    best.map(|(_, _, _, std::cmp::Reverse(a), std::cmp::Reverse(b))| (a, b))
}

#[cfg(test)]
mod tests;
