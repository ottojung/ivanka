use super::{Overhang, Reads};

/// Below this many exact overlaps a contig end cannot extend (the seed
/// walks need four reads), so only then are near-exact overlaps admitted.
/// Ends that already have that support keep exactly their former reads.
const THIN_SUPPORT: usize = 4;

impl Reads {
    // Returns overhangs from reads overlapping the right end of contig. No aligner or
    // read mapper: a k-mer is only an inverted-index lookup; the overlap is compared
    // base by base, exactly unless too few exact reads reach this end.
    pub(crate) fn overhang_hits(&self, contig: &[u8]) -> Vec<Overhang> {
        let exact = self.scan_hits(contig, false);
        if exact.len() >= THIN_SUPPORT {
            return exact;
        }
        self.scan_hits(contig, true)
    }
}
