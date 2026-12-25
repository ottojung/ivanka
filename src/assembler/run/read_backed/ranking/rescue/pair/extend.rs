//! Append near-copies that are divergent from both mask-pair members.
use super::measure::{canonical, containment, jaccard, NEAR};
use super::rolling_canonical_kmers;
use std::cmp::Reverse;
use std::collections::HashSet;

const MIN_PAIRS: usize = 100;

pub(super) fn extend(
    out: &mut Vec<(String, Vec<u8>)>,
    seqs: &[Vec<u8>],
    pairs: &[usize],
    a: usize,
    b: usize,
    max: usize,
) {
    if out.len() >= max {
        return;
    }
    let sets: Vec<HashSet<u64>> = seqs
        .iter()
        .map(|s| rolling_canonical_kmers(s).collect())
        .collect();
    let mut order: Vec<usize> = (1..seqs.len())
        .filter(|&i| i != a && i != b && pairs[i] >= MIN_PAIRS)
        .filter(|&i| containment(&sets[i], &sets[0]) >= NEAR)
        .filter(|&i| jaccard(&sets[i], &sets[a]) < NEAR)
        .filter(|&i| jaccard(&sets[i], &sets[b]) < NEAR)
        .collect();
    order.sort_by_key(|&i| (Reverse(pairs[i]), canonical(&seqs[i])));
    let mut chosen = vec![a, b];
    for i in order {
        if out.len() >= max {
            break;
        }
        if chosen.iter().any(|&j| jaccard(&sets[i], &sets[j]) >= NEAR) {
            continue;
        }
        eprintln!("IVANKA_RESCUE_APPEND component={i}");
        let header = format!(">ivanka_reservoir_{} len={}", i, seqs[i].len());
        out.push((header, seqs[i].clone()));
        chosen.push(i);
    }
}
