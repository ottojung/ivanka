//! Bounded-mismatch containment for the residual pair filter.

use self::hamming::{budget, seeds, within};
use super::{encode, Filter, K};

mod hamming;

impl Filter<'_> {
    /// A mate is explained when some contig position matches it within the
    /// budget, in this orientation; N in either sequence is a wildcard.
    pub(crate) fn approx(&self, needle: &[u8]) -> bool {
        if needle.is_empty() {
            return false;
        }
        let limit = budget(needle.len());
        let Some(offsets) = seeds(needle.len(), limit) else {
            return self.scan(needle, limit);
        };
        if offsets.iter().any(|&o| self.seeded(needle, o, limit)) {
            return true;
        }
        // A seed holding N has no exact anchor, so the pigeonhole
        // guarantee is lost and the slow full scan decides.
        offsets.iter().any(|&o| encode(&needle[o..o + K]).is_none()) && self.scan(needle, limit)
    }

    /// Verify the exact seed hits at their implied needle offset.
    fn seeded(&self, needle: &[u8], offset: usize, limit: usize) -> bool {
        let Some(code) = encode(&needle[offset..offset + K]) else {
            return false;
        };
        self.starts.get(&code).is_some_and(|starts| {
            starts.iter().any(|&(c, p)| {
                let (start, len) = (p as usize, needle.len());
                start >= offset
                    && start - offset + len <= self.contigs[c as usize].len()
                    && within(
                        &self.contigs[c as usize][start - offset..start - offset + len],
                        needle,
                        limit,
                    )
            })
        })
    }

    /// Every contig position, for needles no seed can anchor.
    fn scan(&self, needle: &[u8], limit: usize) -> bool {
        let len = needle.len();
        self.contigs
            .iter()
            .any(|c| c.len() >= len && c.windows(len).any(|w| within(w, needle, limit)))
    }
}
