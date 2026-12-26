use super::{rolling_canonical_kmers, HashSet, Kept};

impl Kept {
    pub(in super::super) fn push(&mut self, seq: Vec<u8>, support: usize, seed: bool) {
        self.sets.push(rolling_canonical_kmers(&seq).collect());
        self.seqs.push(seq);
        self.support.push(support);
        self.seeds.push(seed);
    }

    /// Put `seq` in the slot of the first covered contig, with `support`,
    /// and drop the other covered contigs. Their 31-mer sets lie inside the
    /// candidate's; that compares sets, not positions, so a dropped contig
    /// need not be a substring of `seq`.
    pub(super) fn take(
        &mut self,
        covered: &[usize],
        seq: &[u8],
        mine: HashSet<u64>,
        support: usize,
    ) {
        let old = self.seqs[covered[0]].len();
        eprintln!(
            "IVANKA_SELECTION_EXTENDED {old} {} {}",
            seq.len(),
            covered.len()
        );
        for &j in covered[1..].iter().rev() {
            self.seqs.remove(j);
            self.support.remove(j);
            self.seeds.remove(j);
            self.sets.remove(j);
        }
        let slot = covered[0];
        (self.seqs[slot], self.sets[slot]) = (seq.to_vec(), mine);
        self.support[slot] = support;
    }
}
