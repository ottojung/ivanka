use super::rolling_canonical_kmers;
use super::FastMap;
use std::cmp::Reverse;

/// Minimum unique exact anchors required to place a mate on a sequence.
pub(super) const MIN_ANCHOR: usize = 8;

/// A placed mate: `(start offset on the sequence, forward orientation)`.
pub(super) type Mapped = (usize, bool);

/// Reusable offset histogram of one read orientation, biased non-negative.
pub(super) type Votes = FastMap<u64, usize>;

/// Both mates of one original pair placed on one sequence, in order:
/// `(left mate, left start, right mate, right start)`.
pub(super) type Pair<'a> = (&'a [u8], usize, &'a [u8], usize);

/// Insert gap allowed between the two mates of a spanning pair.
pub(super) const MAX_GAP: i64 = 2000;

/// Unique canonical k-mers of one sequence, for exact anchor voting.
pub(super) struct Index {
    pub(super) pos: FastMap<u64, u32>,
    len: usize,
}

impl Index {
    pub(super) fn new(seq: &[u8]) -> Self {
        let mut pos = FastMap::default();
        let mut dup = FastMap::default();
        for (i, k) in rolling_canonical_kmers(seq).enumerate() {
            if pos.insert(k, i as u32).is_some() {
                dup.insert(k, ());
            }
        }
        pos.retain(|k, _| !dup.contains_key(k));
        Self {
            pos,
            len: seq.len(),
        }
    }

    /// Place a read by concentrated unique anchors. `kmers` is the read's
    /// canonical k-mer list; its reverse complement is the same list reversed.
    /// Ties resolve to the forward orientation, then the smallest offset.
    pub(super) fn map(&self, kmers: &[u64], read_len: usize, votes: &mut Votes) -> Option<Mapped> {
        let mut best: Option<(usize, bool, Reverse<u64>, i64)> = None;
        for forward in [true, false] {
            votes.clear();
            for (i, _) in kmers.iter().enumerate() {
                let k = kmers[if forward { i } else { kmers.len() - 1 - i }];
                if let Some(&p) = self.pos.get(&k) {
                    let key = p as u64 + read_len as u64 - i as u64;
                    *votes.entry(key).or_default() += 1;
                }
            }
            for (&key, &count) in votes.iter() {
                let off = key as i64 - read_len as i64;
                if off < 0 || off as usize + read_len > self.len {
                    continue;
                }
                best = best.max(Some((count, forward, Reverse(key), off)));
            }
        }
        let (count, forward, _, off) = best?;
        (count >= MIN_ANCHOR).then_some((off as usize, forward))
    }
}
