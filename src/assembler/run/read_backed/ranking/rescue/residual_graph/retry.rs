//! Bounded retry over the ranked seed sources of one residual recovery.
//!
//! Admission ranks sources by residual support. The top source usually holds
//! the only reconstructible path, so retry is bounded: it may add a recovery
//! the first source missed, never an unbounded search. Candidates for every
//! attempted source are generated before the graph is dropped, keeping the
//! graph's lifetime identical to the single-source pass.
use super::{graph, paths, select, wide_masks, Reads};

/// Sources tried per recovery: three only under the experiment feature.
pub(super) const BOUND: usize = if cfg!(feature = "residual-alt-retry-experiment") {
    3
} else {
    1
};

pub(super) fn recover(
    graph: graph::Graph,
    seqs: &[Vec<u8>],
    reads: &Reads,
    eligible: &[bool],
    alts: &[usize],
    scaffolds: &[usize],
) -> Option<(Vec<paths::Candidate>, usize, usize)> {
    let sources = &alts[..alts.len().min(BOUND)];
    let generated: Vec<_> = sources
        .iter()
        .filter_map(|&alt| {
            let candidates = paths::generate(&graph, seqs, alt, scaffolds);
            (!candidates.is_empty()).then_some(candidates)
        })
        .collect();
    drop(graph);
    first_accepted(generated, |candidates| {
        let (a, b) = choose(seqs, reads, eligible, &candidates)?;
        Some((candidates, a, b))
    })
}

/// Try each generated source in rank order and stop at the first accepted one.
fn first_accepted<T, U>(items: Vec<T>, mut accept: impl FnMut(T) -> Option<U>) -> Option<U> {
    items.into_iter().find_map(|item| accept(item))
}

fn choose(
    seqs: &[Vec<u8>],
    reads: &Reads,
    eligible: &[bool],
    candidates: &[paths::Candidate],
) -> Option<(usize, usize)> {
    let mut all: Vec<&[u8]> = seqs.iter().map(Vec::as_slice).collect();
    all.extend(candidates.iter().map(|c| c.seq.as_slice()));
    let mut allowed = eligible.to_vec();
    allowed.resize(all.len(), true);
    let masks = wide_masks(&all, reads, &allowed);
    select::choose(&all, candidates, &masks)
}

#[cfg(test)]
mod tests;
