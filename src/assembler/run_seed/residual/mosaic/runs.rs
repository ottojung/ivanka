use std::collections::HashSet;

use super::{encode, rc, rolling_canonical_kmers, K};

/// Maximal base intervals of `fresh` sharing a canonical 31-mer run with one
/// emitted contig, tagged by that contig's index. Keeping sources separate
/// exposes a switch between two emitted haplotypes that a merged k-mer set
/// would hide inside one long non-novel run.
pub(super) fn of_sources(contigs: &[Vec<u8>], fresh: &[u8]) -> Vec<(usize, usize, usize)> {
    let mut out = Vec::new();
    for (source, contig) in contigs.iter().enumerate() {
        let known: HashSet<u64> = rolling_canonical_kmers(contig).collect();
        for (start, end) in shared(fresh, &known) {
            out.push((start, end, source));
        }
    }
    out
}

fn shared(fresh: &[u8], known: &HashSet<u64>) -> Vec<(usize, usize)> {
    let mut runs = Vec::new();
    let mut start = None;
    for (i, window) in fresh.windows(K).enumerate() {
        if canonical(window).is_some_and(|k| known.contains(&k)) {
            start.get_or_insert(i);
        } else if let Some(first) = start.take() {
            runs.push((first, i - 1 + K));
        }
    }
    if let Some(first) = start {
        runs.push((first, fresh.len()));
    }
    runs
}

fn canonical(window: &[u8]) -> Option<u64> {
    let forward = encode(window)?;
    let reverse = encode(&rc(window))?;
    Some(forward.min(reverse))
}
