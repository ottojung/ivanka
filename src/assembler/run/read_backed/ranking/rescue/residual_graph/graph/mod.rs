use super::{encode, rc, Reads};
use std::collections::{HashMap, HashSet};
mod cost;
mod walk;
mod words;
pub(super) use {walk::extend, words::canonical};

pub(super) type Graph = HashMap<u64, u32>;

/// Bound both the sampled pairs and the number of distinct edges. Abandon
/// the entire experiment on overflow instead of silently pruning evidence.
pub(super) fn build(reads: &Reads) -> Option<Graph> {
    let mut graph = Graph::new();
    let mut seen = HashSet::new();
    for pair in reads.seqs.as_chunks::<4>().0.iter().take(200_000) {
        let a = pair[0].as_slice().min(pair[1].as_slice());
        let b = pair[2].as_slice().min(pair[3].as_slice());
        if !seen.insert((a.min(b), a.max(b))) {
            continue;
        }
        for read in [&pair[0], &pair[2]] {
            for (_, word) in canonical(read) {
                let n = graph.entry(word).or_default();
                *n = n.saturating_add(1);
                if graph.len() > 1_000_000 {
                    return None;
                }
            }
        }
    }
    graph.retain(|_, n| *n >= 4);
    Some(graph)
}

#[cfg(test)]
mod tests;
