use super::{native_fragments, rolling_canonical_kmers, write_results, Reads};
mod finish;
pub(super) use finish::finish;
use std::collections::HashSet;

/// Reciprocal redundancy does not erase a shorter path contained in a mosaic.
fn duplicate(a: &HashSet<u64>, b: &HashSet<u64>) -> bool {
    let common = a.intersection(b).count();
    common * 100 >= a.len() * 95 && common * 100 >= b.len() * 95
}

/// With seeded emission the residual pass is otherwise unreachable and seeded
/// retention fills every slot, so reserve a bounded number of slots for it.
/// The reservation is active only with the default-off feature.
pub(super) fn selected_max(max: usize, seeded: bool) -> usize {
    #[cfg(feature = "residual-fragment-seeded-emission")]
    {
        max - if seeded { 4.min(max / 2) } else { 0 }
    }
    #[cfg(not(feature = "residual-fragment-seeded-emission"))]
    {
        let _ = seeded;
        max
    }
}

pub(super) fn prepare(standard: bool, seqs: &[Vec<u8>], counts: &[usize]) -> Vec<Vec<u8>> {
    if !standard {
        return Vec::new();
    }
    let mut order: Vec<_> = (0..seqs.len())
        .filter(|&i| seqs[i].len() >= 500 && counts[i] > 0)
        .collect();
    order.sort_unstable_by(|&a, &b| {
        (counts[b] as u128 * seqs[a].len() as u128)
            .cmp(&(counts[a] as u128 * seqs[b].len() as u128))
            .then_with(|| counts[b].cmp(&counts[a]))
            .then_with(|| seqs[a].cmp(&seqs[b]))
    });
    let mut words = Vec::new();
    let mut pool = Vec::new();
    for i in order {
        let keys: HashSet<_> = rolling_canonical_kmers(&seqs[i]).collect();
        if keys.is_empty() || words.iter().any(|w| duplicate(&keys, w)) {
            continue;
        }
        words.push(keys);
        pool.push(seqs[i].clone());
        if pool.len() == 15 {
            break;
        }
    }
    pool
}

#[cfg(test)]
mod tests;
