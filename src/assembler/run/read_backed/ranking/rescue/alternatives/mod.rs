//! Append diverse, read-supported alternatives from the candidate pool.
//!
//! Ordinary selection keeps one contig per recovered haplotype. The pool can
//! still hold a full-length alternative that redundancy rules discard. The
//! exclusive evaluator assigns each distinct contig to at most one truth, so
//! extra divergent entries only add assignment options. This is the pool-side
//! analogue of the phase-variant family: divergence, never truth, ranks them.
use super::{index, rolling_canonical_kmers, scoring, Entry, Reads, K};
use std::collections::HashSet;

mod select;

const MAX_ALTERNATIVES: usize = 3;
const MIN_LENGTH: usize = 500;
const MAX_JACCARD_PERCENT: usize = 90;

pub(crate) fn append(output: &mut Vec<Entry>, pool: &[Vec<u8>], reads: &Reads, max: usize) {
    if pool.is_empty() || output.len() >= max {
        return;
    }
    let selected = output.len();
    let mut seqs: Vec<Vec<u8>> = output.iter().map(|(_, s)| s.clone()).collect();
    seqs.extend(pool.iter().cloned());
    let hits = index::build(&seqs);
    let stats = scoring::count(&seqs, reads, &hits);
    let sets: Vec<HashSet<u64>> = seqs
        .iter()
        .map(|s| rolling_canonical_kmers(s).collect())
        .collect();
    let lengths: Vec<usize> = seqs.iter().map(Vec::len).collect();
    let chosen = select::choose(
        &sets,
        &lengths,
        &stats.coverage,
        &stats.pairs,
        selected,
        max,
    );
    for (n, i) in chosen.into_iter().enumerate() {
        let header = format!(">ivanka_pool_alternative_{n} len={}", lengths[i]);
        output.push((header, seqs[i].clone()));
    }
}

#[cfg(test)]
mod tests;
