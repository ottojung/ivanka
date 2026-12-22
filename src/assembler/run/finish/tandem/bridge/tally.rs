use super::propose::Proposal;
use super::{encode, K, MIN_SUPPORT};
use std::collections::{HashMap, HashSet};

/// Turn observed read suffixes into supported bridge proposals.
pub(super) fn tally(
    left: usize,
    suffixes: &[(Vec<u8>, u32)],
    starts: &HashMap<u64, Vec<(usize, bool)>>,
    max_gap: usize,
) -> Vec<Proposal> {
    let mut support: HashMap<(usize, bool, Vec<u8>), HashSet<u32>> = HashMap::new();
    for (suffix, id) in suffixes {
        if suffix.len() < K {
            continue;
        }
        for gap in 0..=suffix.len().saturating_sub(K).min(max_gap) {
            let Some(key) = encode(&suffix[gap..gap + K]) else {
                continue;
            };
            for &(right, flipped) in starts.get(&key).map(Vec::as_slice).unwrap_or(&[]) {
                support
                    .entry((right, flipped, suffix[..gap].to_vec()))
                    .or_default()
                    .insert(*id);
            }
        }
    }
    support
        .into_iter()
        .filter(|(_, ids)| ids.len() >= MIN_SUPPORT)
        .map(|((right, flipped, gap), ids)| Proposal {
            left,
            right,
            flipped,
            gap,
            support: ids.len(),
        })
        .collect()
}
