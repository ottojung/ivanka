#[cfg(test)]
use super::choose_extension;
use std::collections::HashSet;

/// Break equal raw allele counts using mates that supported the prior path.
/// Overhang IDs have already collapsed the two orientations of each read.
pub(crate) fn choose_linked_extension(
    overhangs: &[impl AsRef<[u8]>],
    ids: &[u32],
    history: &HashSet<u32>,
    min_cov: usize,
    min_ratio: usize,
    max_extension: usize,
) -> Vec<u8> {
    assert_eq!(overhangs.len(), ids.len());
    let mut remaining = overhangs
        .iter()
        .zip(ids)
        .map(|(suffix, id)| (suffix.as_ref(), history.contains(&(*id ^ 1))))
        .collect::<Vec<_>>();
    let mut out = Vec::new();
    for i in 0..max_extension {
        let mut votes = [(0usize, 0usize); 4];
        for &(suffix, linked) in &remaining {
            if let Some(&base) = suffix.get(i) {
                if let Some(j) = b"ACGT".iter().position(|b| *b == base) {
                    votes[j].0 += 1;
                    votes[j].1 += usize::from(linked);
                }
            }
        }
        let mut counts = votes.map(|vote| vote.0);
        counts.sort_unstable_by(|a, b| b.cmp(a));
        if counts[0] < min_cov || counts[0] < min_ratio.saturating_mul(counts[1]) {
            break;
        }
        // The raw count is the first tuple component, so mate evidence
        // cannot overturn the raw majority or satisfy the raw ratio gate.
        let best = votes.iter().max().unwrap();
        let base = b"ACGT"[votes.iter().position(|v| v == best).unwrap()];
        out.push(base);
        remaining.retain(|(suffix, _)| suffix.get(i) == Some(&base));
    }
    out
}

#[cfg(test)]
mod tests;
