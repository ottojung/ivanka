use super::rolling_canonical_kmers;
use std::collections::{HashMap, HashSet};

/// The written contigs' 31-mers, which contigs hold which, and how many
/// kept copies each 31-mer has.
pub(super) struct Words<'a> {
    seqs: &'a [&'a [u8]],
    words: Vec<HashSet<u64>>,
    held: Vec<Vec<bool>>,
    copies: HashMap<u64, usize>,
}

impl<'a> Words<'a> {
    pub(super) fn new(seqs: &'a [&'a [u8]]) -> Self {
        let words: Vec<HashSet<u64>> = seqs
            .iter()
            .map(|s| rolling_canonical_kmers(s).collect())
            .collect();
        let shared = |i: usize, j: usize| words[i].iter().filter(|k| words[j].contains(k)).count();
        // held[i][j]: contig j alone holds 95% of contig i's 31-mers.
        let held = (0..seqs.len())
            .map(|i| {
                (0..seqs.len())
                    .map(|j| j != i && shared(i, j) * 20 >= words[i].len() * 19)
                    .collect()
            })
            .collect();
        let mut copies = HashMap::new();
        words
            .iter()
            .flatten()
            .for_each(|&k| *copies.entry(k).or_default() += 1);
        Words {
            seqs,
            words,
            held,
            copies,
        }
    }

    /// Contig `i` may go: it is kept, no kept contig alone holds it, some
    /// other kept contig is as long (never the longest, so two pieces that
    /// cover a genome stay apart), and every 31-mer has another kept copy.
    pub(super) fn open(&self, i: usize, keep: &[bool]) -> bool {
        let others = |j: usize| j != i && keep[j];
        keep[i]
            && !self.words[i].is_empty()
            && !(0..keep.len()).any(|j| others(j) && self.held[i][j])
            && (0..keep.len()).any(|j| others(j) && self.seqs[j].len() >= self.seqs[i].len())
            && self.words[i].iter().all(|k| self.copies[k] > 1)
    }

    pub(super) fn remove(&mut self, i: usize) {
        for k in &self.words[i] {
            *self.copies.get_mut(k).unwrap() -= 1;
        }
    }
}
