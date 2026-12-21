use super::fit::Fit;
use std::collections::BTreeMap;

const MIN_UNION_SHARE: usize = 60;
const MAX_SHARED_SHARE: usize = 20;

pub(super) fn best(
    masks: &[u16],
    eligible: &[bool],
    lengths: &[usize],
    primary: usize,
) -> Option<(usize, usize)> {
    let placed = masks.iter().filter(|&&m| m != 0).count();
    let primary_support = masks.iter().filter(|&&m| m & (1 << primary) != 0).count();
    if placed == 0 || primary_support == 0 {
        return None;
    }
    let mut histogram = BTreeMap::new();
    for &m in masks {
        *histogram.entry(m).or_insert(0usize) += 1;
    }
    let hist: Vec<_> = histogram.into_iter().collect();
    let mut best = None;
    for a in 0..eligible.len() {
        for b in a + 1..eligible.len() {
            if !eligible[a]
                || !eligible[b]
                || lengths[a].min(lengths[b]) * 5 < lengths[a].max(lengths[b]) * 4
            {
                continue;
            }
            let fit = Fit::count(&hist, a, b, primary);
            let shared = fit.union - fit.first_only - fit.second_only;
            if fit.union * 100 < placed * MIN_UNION_SHARE
                || shared * 100 > fit.union * MAX_SHARED_SHARE
                || fit.union <= primary_support
            {
                continue;
            }
            let key = (
                fit.union,
                fit.first_only.min(fit.second_only),
                std::cmp::Reverse(a),
                std::cmp::Reverse(b),
            );
            if best.is_none_or(|old| key > old) {
                best = Some(key);
            }
        }
    }
    best.map(|(_, _, std::cmp::Reverse(a), std::cmp::Reverse(b))| (a, b))
}
