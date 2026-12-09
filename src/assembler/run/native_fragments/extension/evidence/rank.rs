use super::{overlap, rolling_canonical_kmers};
use std::collections::{HashMap, HashSet};

/// Minimum distinct witnesses supporting a retained extension by default.
pub(super) const MIN_SUPPORT: usize = 15;

/// Rank verified fragments by their weakest locally observed context.
pub(super) fn eligible(
    candidates: &[(Vec<u8>, usize)],
    witnessed: &HashSet<Vec<u8>>,
    counts: &HashMap<u64, usize>,
    total: usize,
) -> Vec<(Vec<u8>, usize)> {
    let mut eligible = candidates
        .iter()
        .filter_map(|(seq, _)| {
            if !witnessed.contains(&overlap::canonical(seq)) {
                return None;
            }
            let floor = rolling_canonical_kmers(seq).map(|k| counts[&k]).min()?;
            (floor >= MIN_SUPPORT && floor.saturating_mul(100) >= total)
                .then(|| (seq.clone(), floor))
        })
        .collect::<Vec<_>>();
    order(&mut eligible);
    eligible
}

/// Strongest weakest-context support first, then length, then content.
pub(super) fn order(eligible: &mut [(Vec<u8>, usize)]) {
    eligible.sort_by(|a, b| {
        b.1.cmp(&a.1)
            .then_with(|| b.0.len().cmp(&a.0.len()))
            .then_with(|| a.0.cmp(&b.0))
    });
}
