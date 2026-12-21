//! Decide whether one ranked path joins the collected novel family.
use super::{Entry, K};
use std::collections::HashSet;

/// True when `support` original pairs, excluding the primary, attest the path.
/// The share is the abundance floor used by the other component estimators.
#[cfg(feature = "component-near-copy-experiment")]
pub(super) fn attested(support: usize, placed: usize, floor: usize) -> bool {
    support >= floor && support * 20 >= placed
}

/// Keep a path that is not represented, or one that is a near-copy but has its
/// own component. With the experiment off the second case is never admitted.
pub(super) fn admit(
    emitted: &[Entry],
    kept: &[(Vec<u8>, bool)],
    contigs: &[Vec<u8>],
    i: usize,
    support: usize,
    placed: usize,
    floor: usize,
) -> Option<(Vec<u8>, bool)> {
    let seq = &contigs[i];
    let copy = emitted
        .iter()
        .map(|entry| &entry.1)
        .chain(kept.iter().map(|(s, _)| s))
        .any(|other| near_copy(seq, other));
    #[cfg(feature = "component-near-copy-experiment")]
    let own_component = attested(support, placed, floor);
    #[cfg(not(feature = "component-near-copy-experiment"))]
    let own_component = false;
    let _ = (support, placed, floor);
    if copy && !own_component {
        return None;
    }
    Some((seq.clone(), own_component))
}

/// A path is a near-copy when at least 95% of its K-mers occur in `other`.
pub(super) fn near_copy(path: &[u8], other: &[u8]) -> bool {
    let reverse = crate::assembler::run::rc(other);
    let words: HashSet<_> = other.windows(K).chain(reverse.windows(K)).collect();
    let shared = path.windows(K).filter(|kmer| words.contains(kmer)).count();
    shared * 20 >= (path.len() - K + 1) * 19
}
