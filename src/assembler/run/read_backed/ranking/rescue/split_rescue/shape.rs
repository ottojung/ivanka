use super::rolling_canonical_kmers;
use std::collections::HashSet;

fn shape(base: usize, a: usize, b: usize) -> bool {
    a.min(b) * 5 >= a.max(b) * 4 && base * 2 >= a.max(b) * 3 && (a + b) * 100 <= base * 115
}

fn coverage(base: &HashSet<u64>, a: &HashSet<u64>, b: &HashSet<u64>) -> bool {
    !base.is_empty()
        && !a.is_empty()
        && !b.is_empty()
        && a.intersection(b).count() * 10 >= a.len().max(b.len())
        && base
            .iter()
            .filter(|k| a.contains(k) || b.contains(k))
            .count()
            * 100
            >= base.len() * 95
}

pub(super) fn pairs(seqs: &[Vec<u8>], eligible: &[bool]) -> Vec<(usize, usize)> {
    let lengths: Vec<_> = seqs.iter().map(Vec::len).collect();
    let mut candidates = Vec::new();
    for a in 1..seqs.len() {
        for b in a + 1..seqs.len() {
            if eligible[a] && eligible[b] && shape(lengths[0], lengths[a], lengths[b]) {
                candidates.push((a, b));
            }
        }
    }
    if candidates.is_empty() {
        return candidates;
    }
    let words: Vec<HashSet<_>> = seqs
        .iter()
        .map(|s| rolling_canonical_kmers(s).collect())
        .collect();
    candidates.retain(|&(a, b)| coverage(&words[0], &words[a], &words[b]));
    candidates
}

#[cfg(test)]
mod tests;
