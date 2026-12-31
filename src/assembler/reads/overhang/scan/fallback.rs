use super::{Overhang, Reads};

/// Below this many exact overlaps a contig end cannot extend (the seed
/// walks need four reads), so only then are near-exact overlaps admitted,
/// and only in a thin sample: in a deep mixture an end with few exact
/// reads is a minor strain's, and near-exact reads there are the other
/// strains' (on December 31, 2026 they joined strains of two four-strain
/// mixtures and a two-strain sample of the 117 replacement inputs).
/// Ends that already have that support keep exactly their former reads.
const THIN_SUPPORT: usize = 4;

impl Reads {
    // Returns overhangs from reads overlapping the right end of contig. No aligner or
    // read mapper: a k-mer is only an inverted-index lookup; the overlap is compared
    // base by base, exactly unless too few exact reads reach this end of a
    // thin sample.
    pub(crate) fn overhang_hits(&self, contig: &[u8]) -> Vec<Overhang> {
        let exact = self.scan_hits(contig, false);
        if exact.len() >= THIN_SUPPORT || !self.seed_counts.thin() {
            return exact;
        }
        self.scan_hits(contig, true)
    }
}
