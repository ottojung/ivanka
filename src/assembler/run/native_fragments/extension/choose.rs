use super::{rc, rolling_canonical_kmers};
use std::collections::HashSet;

/// A chosen extension: `(slot, sequence, distinct new k-mers, support)`.
pub(super) type Extension = (usize, Vec<u8>, usize, usize);

/// First exact occurrence of an intact old sequence in this orientation.
pub(super) fn position(old: &[u8], seq: &[u8]) -> Option<usize> {
    let size = old.len().max(1);
    seq.windows(size)
        .position(|w| w == old)
        .filter(|_| seq.len() > old.len())
}

/// Keep the old orientation and require every old base to remain intact.
pub(super) fn containing(old: &[u8], seq: &[u8]) -> Option<Vec<u8>> {
    if position(old, seq).is_some() {
        return Some(seq.to_vec());
    }
    let reversed = rc(seq);
    (rc(&reversed) == seq && position(old, &reversed).is_some()).then_some(reversed)
}

pub(super) fn best(
    contigs: &[Vec<u8>],
    represented: &HashSet<u64>,
    candidates: &[(Vec<u8>, usize)],
) -> Option<Extension> {
    let mut best: Option<Extension> = None;
    for (slot, old) in contigs.iter().enumerate() {
        for (seq, support) in candidates {
            let Some(seq) = containing(old, seq) else {
                continue;
            };
            let gain = rolling_canonical_kmers(&seq)
                .filter(|k| !represented.contains(k))
                .collect::<HashSet<_>>()
                .len();
            if gain > 0 && best.as_ref().is_none_or(|b| (gain, *support) > (b.2, b.3)) {
                best = Some((slot, seq, gain, *support));
            }
        }
    }
    best
}
