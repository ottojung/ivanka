use super::{Overhang, Reads};
use std::collections::HashMap;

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
        let near = self.scan_hits(contig, true);
        let differences: Vec<Vec<(usize, u8)>> =
            near.iter().map(|o| self.differences(contig, o)).collect();
        let mut seen: HashMap<(usize, u8), usize> = HashMap::new();
        differences
            .iter()
            .flatten()
            .for_each(|&d| *seen.entry(d).or_default() += 1);
        // A sequencing error is one read's; a difference two reads share at
        // the same base is another strain's (a minor strain's end in a deep
        // mixture), and its reads would join the strains.
        let scattered = |d: &Vec<(usize, u8)>| d.iter().all(|x| seen[x] < 2);
        let keep = near.iter().zip(&differences).filter(|(_, d)| scattered(d));
        keep.map(|(&o, _)| o).collect()
    }

    /// Where a read's overlap differs from the contig end: (bases from the
    /// end, read base).
    fn differences(&self, contig: &[u8], hit: &Overhang) -> Vec<(usize, u8)> {
        let read = &self.seqs[hit.read as usize];
        let span = (hit.start as usize).min(contig.len());
        let pairs = (0..span).map(|j| {
            (
                j,
                read[hit.start as usize - 1 - j],
                contig[contig.len() - 1 - j],
            )
        });
        pairs
            .filter(|(_, r, c)| r != c)
            .map(|(j, r, _)| (j, r))
            .collect()
    }
}
