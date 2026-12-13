//! Greedy max-min canonical 31-mer divergence among read-supported entries.
use super::{K, MAX_ALTERNATIVES, MAX_JACCARD_PERCENT, MIN_LENGTH};
use std::collections::HashSet;

pub(super) fn choose(
    sets: &[HashSet<u64>],
    lengths: &[usize],
    coverage: &[usize],
    pairs: &[usize],
    selected: usize,
    max: usize,
) -> Vec<usize> {
    let mut used: Vec<usize> = (0..selected).collect();
    let mut chosen = Vec::new();
    while chosen.len() < MAX_ALTERNATIVES && selected + chosen.len() < max {
        let pick = (selected..sets.len())
            .filter(|&i| !chosen.contains(&i) && lengths[i] >= MIN_LENGTH)
            .filter(|&i| coverage[i] * 100 >= (lengths[i] - K + 1) * 95)
            .filter(|&i| !used.iter().any(|&j| sets[i] == sets[j]))
            .filter_map(|i| {
                let min = used
                    .iter()
                    .map(|&j| {
                        let inter = sets[i].intersection(&sets[j]).count();
                        (inter, sets[i].len() + sets[j].len() - inter)
                    })
                    .min_by(|(x, y), (a, b)| ((x * b) as u128).cmp(&((a * y) as u128)))?;
                (min.0 * 100 < min.1 * MAX_JACCARD_PERCENT).then_some((i, min))
            })
            .min_by(|(i, (x, y)), (j, (a, b))| {
                ((x * b) as u128, pairs[*i], lengths[*i], usize::MAX - i).cmp(&(
                    (a * y) as u128,
                    pairs[*j],
                    lengths[*j],
                    usize::MAX - j,
                ))
            });
        let Some((i, _)) = pick else {
            break;
        };
        used.push(i);
        chosen.push(i);
    }
    chosen
}
