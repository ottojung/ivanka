use super::walk::visit_positioned;
use std::collections::{HashMap, HashSet};

/// Fragment-coordinate support per sampled k-mer: (molecule, coordinate)
/// where coordinate is mate, offset in that mate and canonical orientation.
/// Equal placements of different molecules stay one coordinate; different
/// fragments do not.
pub(super) fn collect(seqs: &[Vec<u8>], molecules: &[u32]) -> HashMap<u64, Vec<(u32, u64)>> {
    let mut seen: HashMap<u64, HashSet<(u32, u64)>> = HashMap::new();
    for (pair, chunk) in seqs.as_chunks::<4>().0.iter().take(50_000).enumerate() {
        for (mate, read) in [(0u64, &chunk[0]), (1u64, &chunk[2])] {
            let mut placed = Vec::new();
            visit_positioned(read, |k, pos, forward| placed.push((k, pos, forward)));
            placed.sort_unstable();
            placed.dedup();
            for (k, pos, forward) in placed {
                let at = (mate << 32) | ((pos as u64) << 1) | u64::from(forward);
                seen.entry(k).or_default().insert((molecules[pair], at));
            }
        }
    }
    seen.into_iter()
        .map(|(k, support)| (k, support.into_iter().collect()))
        .collect()
}

/// True when the support contains two observations with both a different
/// molecule and a different coordinate.
pub(super) fn admissible(support: &[(u32, u64)]) -> bool {
    support.iter().enumerate().any(|(i, &(molecule, at))| {
        support[i + 1..]
            .iter()
            .any(|&(other, there)| molecule != other && at != there)
    })
}

#[cfg(test)]
mod tests;
