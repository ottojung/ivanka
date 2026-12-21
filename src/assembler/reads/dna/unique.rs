//! An overlap anchors a read to one place only when it holds a 31-mer that
//! occurs once in the contig. A read whose overlap lies wholly inside
//! sequence repeated elsewhere in the contig, such as one copy of a terminal
//! repeat, may come from the other copy, so it cannot say what follows here.
use super::{rolling_canonical_kmers, FastMap, K};

/// Canonical 31-mer counts of one contig, kept current while it grows.
#[derive(Default)]
pub(crate) struct KmerCounts(FastMap<u64, u32>);

/// Canonical 31-mer starting at each window, None over a non-ACGT base.
fn windows(seq: &[u8]) -> Vec<Option<u64>> {
    let mut out = vec![None; seq.len().saturating_sub(K - 1)];
    for i in 0..out.len() {
        out[i] = rolling_canonical_kmers(&seq[i..i + K]).next();
    }
    out
}

impl KmerCounts {
    pub(crate) fn of(seq: &[u8]) -> Self {
        let mut counts = Self::default();
        counts.add(seq);
        counts
    }

    /// Count every 31-mer of `seq`, a slice holding only new windows.
    pub(crate) fn add(&mut self, seq: &[u8]) {
        for kmer in rolling_canonical_kmers(seq) {
            *self.0.entry(kmer).or_default() += 1;
        }
    }

    /// Count one 31-base window; false when the contig already held it.
    pub(crate) fn insert_new(&mut self, window: &[u8]) -> bool {
        let Some(kmer) = rolling_canonical_kmers(window).next() else {
            return true;
        };
        let count = self.0.entry(kmer).or_default();
        *count += 1;
        *count == 1
    }

    fn unique(&self, kmer: Option<u64>) -> bool {
        kmer.is_some_and(|k| self.0.get(&k) == Some(&1))
    }

    /// Shortest overlap with the right end of `seq`, within its last
    /// `window` bases, that contains a k-mer occurring once in the contig.
    pub(crate) fn right_overlap(&self, seq: &[u8], window: usize) -> Option<usize> {
        let start = seq.len().saturating_sub(window);
        let found = windows(&seq[start..])
            .into_iter()
            .rposition(|k| self.unique(k))?;
        Some(seq.len() - start - found)
    }
}
