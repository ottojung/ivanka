mod line;
pub(super) use line::Line;
#[cfg(test)]
mod line_tests;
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
    let picked = unique.iter().step_by(step);
    picked
        .map(|&p| (seqs[4 * p].as_slice(), seqs[4 * p + 2].as_slice()))
        .collect()
}

/// Score what was written to `out` against the candidates it came from.
pub(crate) fn after_write(standard: bool, out: &str, candidates: &[Vec<u8>], seqs: &[Vec<u8>]) {
    let Ok(text) = std::fs::read_to_string(out) else {
        return;
    };
    let mut emitted: Vec<Vec<u8>> = Vec::new();
    for line in text.lines() {
        if line.starts_with('>') {
            emitted.push(Vec::new());
        } else if let Some(last) = emitted.last_mut() {
            last.extend_from_slice(line.trim().as_bytes());
        }
    }
    let label = if standard { "standard" } else { "seeded" };
    super::report(label, &emitted, candidates, seqs);
}
