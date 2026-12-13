use super::ranking_score::{ranked_candidates, supported_snv_alternative};
use super::reads::{encode, rolling_canonical_kmers, K};
use std::collections::{HashMap, HashSet};
mod evaluation;
mod kmer;
mod pair_shadow;
mod redundancy;
mod report;
mod selection;
#[cfg(feature = "trim-shared-experiment")]
mod trim;
#[cfg(feature = "trim-shared-experiment")]
pub(super) use trim::trim_shared;
pub(super) type ContigSelection = (Vec<Vec<u8>>, Vec<(Vec<u8>, usize)>);
pub(super) use kmer::canonical_kmer;
#[cfg(all(test, feature = "u-shadow-experiment"))]
pub(crate) use pair_shadow::count_unexplained;
pub(super) use selection::select_supported_contigs_with_kmers;
// Test-only convenience for redundancy rules that need no read evidence.
// Production always passes the read-sampled map so a suppressed Hamming-1
// neighbour cannot be lost without an audit channel.
#[cfg(test)]
pub(super) fn select_supported_contigs(
    seqs: Vec<Vec<u8>>,
    counts: Vec<usize>,
    n: usize,
    protected: usize,
) -> Vec<Vec<u8>> {
    select_supported_contigs_with_kmers(seqs, counts, n, protected, &HashMap::new(), None).0
}
