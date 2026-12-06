//! Experimental conditional pair coverage. Shared fragments carry no
//! discriminatory abundance information. Require substantial absolute
//! support as well as a conditional balance, without assigning shared pairs.
use super::fit::Fit;
use std::collections::BTreeMap;

pub(super) fn best(
    masks: &[u16],
    eligible: &[bool],
    lengths: &[usize],
    primary: usize,
) -> Option<(usize, usize)> {
    let total = masks.len();
    let placed = masks.iter().filter(|&&m| m != 0).count();
    if total == 0
        || placed * 2 < total
        || masks.iter().filter(|&&m| m & (1 << primary) != 0).count() * 100 < total * 15
    {
        return None;
    }
    let mut hist = BTreeMap::new();
    for &m in masks {
        *hist.entry(m).or_insert(0usize) += 1;
    }
    let hist: Vec<_> = hist.into_iter().collect();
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
            if !fit.conditional_admissible(total, placed) {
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

#[cfg(test)]
mod tests;
