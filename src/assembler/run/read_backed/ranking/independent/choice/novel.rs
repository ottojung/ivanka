//! Collect sequence-novel, read-supported paths that a shared backbone hides
//! from the exclusive-primary abundance estimate.
use super::{Entry, K};
use std::collections::HashSet;

mod candidates;
use candidates::ranked;

/// Minimum original pairs that place on a path and not on the primary.
const MIN_SUPPORT: usize = 100;
/// Maximum number of collected novel paths.
const MAX_NOVEL: usize = 3;

/// Novel paths join the output only when the append experiment is built in.
pub(crate) fn collect(
    emitted: &[Entry],
    contigs: &[Vec<u8>],
    eligible: &[bool],
    primary: usize,
    masks: &[u16],
) -> Vec<Vec<u8>> {
    if !cfg!(feature = "novel-path-append-experiment") {
        return Vec::new();
    }
    let mut kept: Vec<Vec<u8>> = Vec::new();
    for (support, i) in ranked(contigs, eligible, primary, masks) {
        if kept.len() == MAX_NOVEL {
            break;
        }
        let seq = &contigs[i];
        if emitted
            .iter()
            .map(|entry| &entry.1)
            .chain(&kept)
            .any(|other| near_copy(seq, other))
        {
            continue;
        }
        eprintln!(
            "IVANKA_NOVEL_PATH component={i} len={} support={support}",
            seq.len()
        );
        kept.push(seq.clone());
    }
    kept
}

/// A path is a near-copy when at least 95% of its K-mers occur in `other`.
fn near_copy(path: &[u8], other: &[u8]) -> bool {
    let reverse = crate::assembler::run::rc(other);
    let words: HashSet<_> = other.windows(K).chain(reverse.windows(K)).collect();
    let shared = path.windows(K).filter(|kmer| words.contains(kmer)).count();
    shared * 20 >= (path.len() - K + 1) * 19
}

#[cfg(all(test, feature = "novel-path-append-experiment"))]
mod tests;
