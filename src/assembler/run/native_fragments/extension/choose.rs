use super::{rc, rolling_canonical_kmers};
use std::collections::HashSet;

pub(super) struct Extension {
    pub(super) slot: usize,
    pub(super) seq: Vec<u8>,
    pub(super) gain: usize,
    support: usize,
}

/// First exact occurrence of an intact old sequence in this orientation.
pub(super) fn position(old: &[u8], seq: &[u8]) -> Option<usize> {
    (seq.len() > old.len() && !old.is_empty())
        .then(|| seq.windows(old.len()).position(|w| w == old))
        .flatten()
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
            let better = best
                .as_ref()
                .is_none_or(|b| (gain, *support) > (b.gain, b.support));
            if gain > 0 && better {
                best = Some(Extension {
                    slot,
                    seq,
                    gain,
                    support: *support,
                });
            }
        }
    }
    best
}
