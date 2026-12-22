use std::collections::HashSet;

/// At most this many original pairs, taken evenly across the input.
pub(super) const SAMPLE: usize = 2000;

/// Mates of evenly spaced original pairs, each distinct pair once: copies
/// of one molecule (PCR duplicates) are one observation. The loader stores
/// each pair as read 1, its reverse complement, read 2, its reverse
/// complement.
pub(super) fn pairs(seqs: &[Vec<u8>]) -> Vec<(&[u8], &[u8])> {
    let mut seen = HashSet::new();
    let unique: Vec<usize> = (0..seqs.len() / 4)
        .filter(|&p| seen.insert((&seqs[4 * p], &seqs[4 * p + 2])))
        .collect();
    let step = unique.len().div_ceil(SAMPLE).max(1);
    unique
        .iter()
        .step_by(step)
        .map(|&p| (seqs[4 * p].as_slice(), seqs[4 * p + 2].as_slice()))
        .collect()
}
