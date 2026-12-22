use super::support;
use std::collections::BTreeMap;

pub(super) fn choose(seqs: &[Vec<u8>], eligible: &[bool], masks: &[u16]) -> Option<(usize, usize)> {
    let total = masks.len();
    let placed = masks.iter().filter(|&&m| m != 0).count();
    if total == 0 || placed * 2 < total {
        return None;
    }
    let baseline = masks.iter().filter(|&&m| m & 1 != 0).count();
    let mut hist = BTreeMap::new();
    for &m in masks {
        *hist.entry(m).or_insert(0usize) += 1;
    }
    let hist: Vec<_> = hist.into_iter().collect();
    super::attr::state(&seqs, total, placed, baseline, &hist);
    let mut best = None;
    for a in 0..seqs.len() {
        for b in a + 1..seqs.len() {
            let (x, y) = (seqs[a].len(), seqs[b].len());
            if !eligible[a] || !eligible[b] || x.min(y) * 5 < x.max(y) * 4 {
                continue;
            }
            let fit = support::fit(&hist, a, b);
            if fit.union * 100 < placed * 90 || fit.smaller * 100 < total * 10 {
                continue;
            }
            let novel = support::novel(&fit, total, baseline, a == 0);
            let split =
                fit.lost * 100 <= baseline * 5 && support::split(&seqs[0], &seqs[a], &seqs[b]);
            let lost_replacement = super::attr::replacement(a, b, &fit, baseline, split);
            if (!novel && !split) || lost_replacement {
                continue;
            }
            let key = (
                fit.union,
                fit.smaller,
                std::cmp::Reverse(x + y),
                std::cmp::Reverse(a),
                std::cmp::Reverse(b),
            );
            if best.is_none_or(|old| key > old) {
                best = Some(key);
            }
        }
    }
    best.map(|(_, _, _, std::cmp::Reverse(a), std::cmp::Reverse(b))| (a, b))
}

#[cfg(test)]
mod tests;
