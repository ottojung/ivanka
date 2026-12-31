mod fallback;
mod match_hit;
mod rolling;
use super::{encode, Overhang, Reads, K};
pub(crate) use rolling::rolling_query;
// Scan successive query 31-mers by shifting their two-bit codes rather than
// re-encoding 31 bases on every overlapping index lookup.
impl Reads {
    // Overhangs from reads overlapping the right end of contig, found through the
    // sparse k-mer index; `tolerant` admits a few substitutions in the overlap.
    fn scan_hits(&self, contig: &[u8], tolerant: bool) -> Vec<Overhang> {
        if contig.len() < K {
            return Vec::new();
        }
        // An extending read may overlap up to its own length minus one.
        // Only the final read-length bases can anchor a read that extends
        // the contig; earlier matches cannot contribute a suffix.
        let start = contig
            .len()
            .saturating_sub(self.max_read_len.saturating_sub(1));
        // Two orientations share one bit per original FASTQ read.
        let read_count = self.seqs.len().div_ceil(2);
        let mut used = vec![0u64; read_count.div_ceil(64)];
        let mut ext = Vec::new();
        let mut previous = None;
        let thin = self.seed_counts.thin();
        for q in start..=contig.len() - K {
            let key = rolling_query(contig, q, previous);
            previous = key;
            let Some(key) = key else {
                continue;
            };
            // Pathological repetitive k-mers cannot be used as reliable extension anchors.
            let Some(hits) = self.index.get(&key).filter(|h| h.len() <= 50000) else {
                continue;
            };
            for hit in hits {
                let original = hit.read / 2;
                let word = original as usize / 64;
                let bit = 1u64 << (original as usize % 64);
                if used[word] & bit != 0 {
                    continue;
                }
                let read = &self.seqs[hit.read as usize];
                let Some(extension) =
                    match_hit::matching_suffix(contig, read, q, hit.pos as usize, tolerant, thin)
                else {
                    continue;
                };
                used[word] |= bit;
                ext.push(Overhang {
                    read: hit.read,
                    start: (read.len() - extension.len()) as u16,
                });
            }
        }
        ext
    }
}
