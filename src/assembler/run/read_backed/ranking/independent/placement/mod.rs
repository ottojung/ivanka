mod ambiguous;
mod approximate;
mod membership;
use super::{encode, K};
use std::collections::HashMap;

// Generous short-read span bound for same-contig, inward-facing mates.
pub(super) const INSERT_MAX: usize = 2000;

pub(super) struct Index<'a> {
    sequence: &'a [u8],
    locations: HashMap<u64, Vec<usize>>,
}

impl<'a> Index<'a> {
    pub(super) fn new(sequence: &'a [u8]) -> Self {
        let mut locations: HashMap<u64, Vec<usize>> = HashMap::new();
        for (i, kmer) in sequence.windows(K).enumerate() {
            if let Some(key) = encode(kmer) {
                locations.entry(key).or_default().push(i);
            }
        }
        Self {
            sequence,
            locations,
        }
    }

    fn unique(&self, read: &[u8]) -> Option<usize> {
        let key = encode(read.get(..K)?)?;
        let mut matches = self
            .locations
            .get(&key)?
            .iter()
            .copied()
            .filter(|&i| self.sequence.get(i..i + read.len()) == Some(read));
        let first = matches.next()?;
        matches.next().is_none().then_some(first)
    }

    pub(super) fn single(&self, forward: &[u8], reverse: &[u8]) -> bool {
        self.unique(forward).is_some() ^ self.unique(reverse).is_some()
    }

    // Same-contig, inward-facing uniquely placed complete mates, as the
    // half-open interval each original pair spans.
    pub(super) fn inward_span(&self, left: &[u8], right_rc: &[u8]) -> Option<(usize, usize)> {
        let (a, b) = (self.unique(left)?, self.unique(right_rc)?);
        (a <= b && b + right_rc.len() - a <= INSERT_MAX).then_some((a, b + right_rc.len()))
    }

    pub(super) fn inward(&self, left: &[u8], right_rc: &[u8]) -> bool {
        self.inward_span(left, right_rc).is_some()
    }

    pub(super) fn paired(&self, pair: &[Vec<u8>]) -> bool {
        self.inward(&pair[0], &pair[3]) ^ self.inward(&pair[2], &pair[1])
    }
}
