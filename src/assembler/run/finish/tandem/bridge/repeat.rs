use super::rolling_canonical_kmers;
use std::collections::HashSet;

/// A joined contig is already represented when this share of its 31-mers is
/// in one existing contig (the duplicate threshold used elsewhere).
const REPEAT: (usize, usize) = (19, 20);

pub(super) fn represented(seq: &[u8], other: &[u8]) -> bool {
    let keys: HashSet<u64> = rolling_canonical_kmers(seq).collect();
    if keys.is_empty() {
        return true;
    }
    let known: HashSet<u64> = rolling_canonical_kmers(other).collect();
    keys.intersection(&known).count() * REPEAT.1 >= keys.len() * REPEAT.0
}
