use super::{rc, rolling_canonical_kmers, K};
use std::collections::HashSet;

/// Exact containment test against the contigs emitted so far.
pub(super) struct Filter<'a> {
    contigs: &'a [Vec<u8>],
    kmers: HashSet<u64>,
}

impl<'a> Filter<'a> {
    pub(super) fn new(contigs: &'a [Vec<u8>]) -> Self {
        let kmers = contigs
            .iter()
            .flat_map(|c| rolling_canonical_kmers(c))
            .collect();
        Self { contigs, kmers }
    }

    /// A mate is explained when it, or its reverse complement, occurs
    /// verbatim in some contig; no approximate match is accepted. A read
    /// sharing no 31-mer with the emitted contigs cannot be contained, so
    /// the exact scan is skipped for almost every read.
    pub(super) fn contains(&self, read: &[u8]) -> bool {
        if read.is_empty() || !self.shares_kmer(read) {
            return false;
        }
        let reverse = rc(read);
        self.contigs
            .iter()
            .any(|c| contains(c, read) || contains(c, &reverse))
    }

    fn shares_kmer(&self, read: &[u8]) -> bool {
        if read.len() < K {
            return true;
        }
        rolling_canonical_kmers(read).any(|k| self.kmers.contains(&k))
    }
}

fn contains(haystack: &[u8], needle: &[u8]) -> bool {
    haystack.len() >= needle.len() && haystack.windows(needle.len()).any(|w| w == needle)
}
