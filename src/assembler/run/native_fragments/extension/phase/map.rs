use super::rolling_canonical_kmers;
use std::cmp::Reverse;
use std::collections::{HashMap, HashSet};

/// Minimum unique exact anchors required to place a mate on a sequence.
pub(super) const MIN_ANCHOR: usize = 8;

/// A placed mate: `(start offset on the sequence, forward orientation)`.
pub(super) type Mapped = (usize, bool);

/// Unique canonical k-mers of one sequence, for exact anchor voting.
pub(super) struct Index {
    pos: HashMap<u64, u32>,
    len: usize,
}

impl Index {
    pub(super) fn new(seq: &[u8]) -> Self {
        let mut pos = HashMap::new();
        let mut dup = HashSet::new();
        for (i, k) in rolling_canonical_kmers(seq).enumerate() {
            if pos.insert(k, i as u32).is_some() {
                dup.insert(k);
            }
        }
        pos.retain(|k, _| !dup.contains(k));
        Self {
            pos,
            len: seq.len(),
        }
    }

    /// Place either stored orientation by concentrated unique anchors.
    /// Ties resolve to the forward orientation, then the smallest offset.
    pub(super) fn map(&self, stored: &[u8], stored_rc: &[u8]) -> Option<Mapped> {
        let mut best: Option<(usize, bool, Reverse<i64>, i64)> = None;
        for (forward, read) in [(true, stored), (false, stored_rc)] {
            let mut votes: HashMap<i64, usize> = HashMap::new();
            for (i, k) in rolling_canonical_kmers(read).enumerate() {
                if let Some(&p) = self.pos.get(&k) {
                    *votes.entry(i64::from(p) - i as i64).or_default() += 1;
                }
            }
            for (off, count) in votes {
                if off < 0 || off as usize + read.len() > self.len {
                    continue;
                }
                let key = (count, forward, Reverse(off), off);
                if best.is_none_or(|b| key > b) {
                    best = Some(key);
                }
            }
        }
        let (count, forward, _, off) = best?;
        (count >= MIN_ANCHOR).then_some((off as usize, forward))
    }
}
