use super::rolling_canonical_kmers;
use std::collections::{HashMap, HashSet};

/// Which contigs stay; `support` holds each contig's placed read pairs.
pub(super) fn keep(seqs: &[&[u8]], support: &[usize]) -> Vec<bool> {
    let words: Vec<HashSet<u64>> = seqs
        .iter()
        .map(|s| rolling_canonical_kmers(s).collect())
        .collect();
    let mut copies: HashMap<u64, usize> = HashMap::new();
    for &k in words.iter().flatten() {
        *copies.entry(k).or_default() += 1;
    }
    let mut keep = vec![true; seqs.len()];
    let held = |i: usize, j: usize| words[i].iter().filter(|k| words[j].contains(k)).count() * 20;
    loop {
        let mosaic = |i: usize, keep: &[bool]| {
            let single =
                (0..seqs.len()).any(|j| j != i && keep[j] && held(i, j) >= words[i].len() * 19);
            keep[i] && !words[i].is_empty() && !single
        };
        let Some(i) = (0..seqs.len())
            .filter(|&i| mosaic(i, &keep) && words[i].iter().all(|k| copies[k] > 1))
            .min_by_key(|&i| (support[i], std::cmp::Reverse(i)))
        else {
            return keep;
        };
        keep[i] = false;
        words[i]
            .iter()
            .for_each(|k| *copies.get_mut(k).unwrap() -= 1);
    }
}
