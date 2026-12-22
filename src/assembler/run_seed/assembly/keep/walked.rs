use std::collections::HashMap;

use super::rolling_canonical_kmers;

/// Canonical 31-mers of accepted haplotype-length contigs, mapped to the
/// index of the first contig holding them, kept as contigs are accepted so a
/// seed lookup costs one hash probe instead of re-rolling every contig.
/// Below the 500 nt haplotype floor a different anchor can still extend
/// through a difficult junction, so short contigs add nothing.
#[derive(Default)]
pub(crate) struct Walked(HashMap<u64, usize>);

impl Walked {
    pub(crate) fn add(&mut self, contig: &[u8], index: usize) {
        if contig.len() >= 500 {
            for kmer in rolling_canonical_kmers(contig) {
                self.0.entry(kmer).or_insert(index);
            }
        }
    }

    pub(crate) fn holds(&self, seed: u64) -> bool {
        self.0.contains_key(&seed)
    }

    /// Remember the highest-coverage seed deferred for each accepted contig.
    pub(crate) fn defer(&self, seed: u64, count: u32, pending: &mut [Option<(u64, u32)>]) {
        if let Some(owner) = self.0.get(&seed) {
            if pending[*owner].is_none_or(|(_, best)| count > best) {
                pending[*owner] = Some((seed, count));
            }
        }
    }

    /// True when `seq` shares at least 95% of its canonical 31-mers with one
    /// accepted contig: a re-walk of represented sequence, not a new one.
    pub(crate) fn near_copy(&self, seq: &[u8]) -> bool {
        let kmers = rolling_canonical_kmers(seq).collect::<Vec<_>>();
        if kmers.is_empty() {
            return true;
        }
        let mut shared = HashMap::<usize, usize>::new();
        for kmer in &kmers {
            if let Some(owner) = self.0.get(kmer) {
                *shared.entry(*owner).or_default() += 1;
            }
        }
        shared.values().any(|count| count * 100 >= kmers.len() * 95)
    }
}
