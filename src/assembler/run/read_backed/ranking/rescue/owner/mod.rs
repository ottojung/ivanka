//! Owner-aware exchange for rescue replacement pairs.
use super::rolling_canonical_kmers;
use std::collections::HashSet;

pub(super) struct Owners {
    words: Vec<HashSet<u64>>,
}

impl Owners {
    pub(super) fn new(seqs: &[Vec<u8>]) -> Self {
        let words = seqs
            .iter()
            .map(|seq| rolling_canonical_kmers(seq).collect())
            .collect();
        Self { words }
    }

    /// Retiring owner 0 is justified only when each incoming contig adds at
    /// least as many canonical 31-mers as the pair drops from that owner.
    pub(super) fn exchange(&self, a: usize, b: usize) -> bool {
        self.margin(a, b) >= 0
    }

    /// How much owner content the pair (a, b) adds over what it drops from
    /// owner 0. The smaller incoming gain is used, so one strong contig
    /// cannot pay for the other; the value orders admissible pairs.
    pub(super) fn margin(&self, a: usize, b: usize) -> i64 {
        let base = &self.words[0];
        let (x, y) = (&self.words[a], &self.words[b]);
        let lost = base
            .iter()
            .filter(|word| !x.contains(word) && !y.contains(word))
            .count();
        let gain_x = x.iter().filter(|word| !base.contains(word)).count();
        let gain_y = y.iter().filter(|word| !base.contains(word)).count();
        gain_x.min(gain_y) as i64 - lost as i64
    }
}

#[cfg(test)]
mod tests;
