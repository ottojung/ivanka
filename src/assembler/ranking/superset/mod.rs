#[cfg(test)]
use super::{encode, select_with_read_depth, FastMap};
use super::{rolling_canonical_kmers, HashSet, ReadHits, K};
mod cross;
mod evidence;
mod run;
mod span;
mod swap;

/// The contigs selection has kept so far, in rank order, with what a swap
/// needs of each. Each kept contig's 31-mer set is built once, when it is
/// kept, rather than once for every redundant candidate.
#[derive(Default)]
pub(super) struct Kept {
    pub(super) seqs: Vec<Vec<u8>>,
    pub(super) support: Vec<usize>,
    seeds: Vec<bool>,
    sets: Vec<HashSet<u64>>,
}

impl Kept {
    /// A redundant candidate that holds every 31-mer of one or more kept,
    /// non-seed contigs and adds one dense run of new 31-mers at one of its
    /// ends carries the same path plus sequence those contigs never reached
    /// (a genome end the cycle walk skipped past a short terminal repeat,
    /// for example). Such a run looks exactly like a chimeric or
    /// contaminant flank, so it must also show the body's read evidence
    /// (see `evidence`). The candidate then takes the first such contig's
    /// slot and the others, whose 31-mers it all holds, are dropped: the
    /// contig count never grows. Returns how many kept contigs it replaced.
    pub(super) fn absorb(&mut self, seq: &[u8], support: usize, reads: &dyn ReadHits) -> usize {
        let kmers: Vec<u64> = rolling_canonical_kmers(seq).collect();
        // Every window must be a 31-mer so that k-mer indices are positions.
        if kmers.len() + K != seq.len() + 1 {
            return 0;
        }
        let Some(end) = run::new_end(&kmers, &self.sets) else {
            return 0;
        };
        let mine: HashSet<u64> = kmers.iter().copied().collect();
        let covered: Vec<usize> = (0..self.sets.len())
            .filter(|&j| !self.seeds[j] && !self.sets[j].is_empty())
            .filter(|&j| self.sets[j].is_subset(&mine))
            .collect();
        let Some(prior) = covered.iter().map(|&j| self.support[j]).max() else {
            return 0;
        };
        if !evidence::comparable(support, prior) || !evidence::supported(seq, &end, reads) {
            return 0;
        }
        // The slot keeps the strongest support of the walks it now stands
        // for: they are one haplotype, and later SNV and unauditable checks
        // weigh a neighbour against that haplotype's abundance. Taking the
        // candidate's lower count would let a neighbour clear the quarter
        // abundance floor only because a longer walk took the slot.
        self.take(&covered, seq, mine, support.max(prior));
        covered.len()
    }
}

#[cfg(test)]
mod fixtures;
#[cfg(test)]
mod tests;
#[cfg(test)]
mod tests_guard;
#[cfg(test)]
mod tests_span;
