use super::ranking_score::{ranked_candidates, supported_snv_alternative};
use super::reads::{encode, rolling_canonical_kmers, FastMap, ReadHits, K};
use std::collections::HashSet;
mod evaluation;
mod kmer;
mod redundancy;
mod report;
mod selection;
#[cfg(test)]
mod shadow_tests;
mod superset;
pub(super) type ContigSelection = (Vec<Vec<u8>>, Vec<(Vec<u8>, usize)>);
pub(super) use kmer::canonical_kmer;
pub(super) use selection::select_with_read_depth;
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
    select_supported_contigs_with_kmers(seqs, counts, n, protected, &FastMap::default()).0
}
// Test-only selection without reads, so no kept contig is ever replaced
// by a longer copy (see superset).
#[cfg(test)]
pub(super) fn select_supported_contigs_with_kmers(
    seqs: Vec<Vec<u8>>,
    counts: Vec<usize>,
    n: usize,
    protected: usize,
    sampled: &FastMap<u64, u32>,
) -> ContigSelection {
    select_with_read_depth(seqs, counts, n, protected, sampled, &())
}
