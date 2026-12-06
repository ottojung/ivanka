use super::{anchors, rolling_canonical_kmers, Candidate};
use std::collections::HashSet;
pub(super) fn retain(seqs: &[Vec<u8>], span: usize, alternatives: &mut Vec<Candidate>) {
    if alternatives.is_empty() {
        return;
    }
    let words: Vec<HashSet<_>> = seqs
        .iter()
        .map(|s| rolling_canonical_kmers(s).collect())
        .collect();
    alternatives.retain(|&(a, b, _)| {
        if words[0].is_empty()
            || words[0]
                .iter()
                .filter(|k| words[a].contains(k) || words[b].contains(k))
                .count()
                * 100
                < words[0].len() * 95
        {
            return false;
        }
        let (s, w) = anchors::describe(&seqs[a], &seqs[b]);
        s >= 8500 && s >= span + 1500 && w >= 9
    });
}
