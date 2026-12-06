use super::{anchors, rolling_canonical_kmers, support};
use std::collections::{BTreeMap, HashSet};

pub(super) type Candidate = (usize, usize, support::Fit);

fn shape(base: usize, a: usize, b: usize) -> bool {
    a.min(b) * 5 >= a.max(b) * 4 && base * 2 >= a.max(b) * 3 && (a + b) * 100 <= base * 115
}

pub(super) fn pairs(seqs: &[Vec<u8>], eligible: &[bool], masks: &[u16]) -> Vec<Candidate> {
    let total = masks.len();
    let placed = masks.iter().filter(|&&m| m != 0).count();
    if placed * 2 < total || total == 0 || !masks.iter().any(|m| m & 1 != 0) {
        return Vec::new();
    }
    let mut hist = BTreeMap::new();
    for &m in masks {
        *hist.entry(m).or_insert(0usize) += 1;
    }
    let hist: Vec<_> = hist.into_iter().collect();
    let mut candidates = Vec::new();
    for a in 1..seqs.len() {
        for b in a + 1..seqs.len() {
            if !eligible[a] || !eligible[b] || !shape(seqs[0].len(), seqs[a].len(), seqs[b].len()) {
                continue;
            }
            let f = support::fit(&hist, a, b);
            if f.union * 100 >= placed * 90 && f.smaller * 100 >= total * 10 {
                candidates.push((a, b, f));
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
    candidates.retain(|&(a, b, _)| {
        !words[0].is_empty()
            && words[0]
                .iter()
                .filter(|k| words[a].contains(k) || words[b].contains(k))
                .count()
                * 100
                >= words[0].len() * 95
            && anchors::related(&seqs[a], &seqs[b])
    });
    candidates
}
