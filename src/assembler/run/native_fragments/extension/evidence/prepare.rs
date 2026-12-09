use super::{overlap, rolling_canonical_kmers};
use std::collections::{HashMap, HashSet};

/// Accepted candidates' canonical full witnesses and requested k-mer keys.
pub(super) fn collect(
    candidates: &[(Vec<u8>, usize)],
    accept: impl Fn(&[u8]) -> bool,
) -> (HashSet<Vec<u8>>, HashMap<u64, usize>) {
    let mut wanted = HashSet::new();
    let mut counts = HashMap::new();
    for (seq, _) in candidates {
        if seq.len() < 31 || seq.iter().any(|b| !b"ACGT".contains(b)) {
            continue;
        }
        if !accept(seq) {
            continue;
        }
        let keys: HashSet<_> = rolling_canonical_kmers(seq).collect();
        if keys.len() != seq.len() - 30 {
            continue;
        }
        wanted.insert(overlap::canonical(seq));
        for k in keys {
            counts.insert(k, 0usize);
        }
    }
    (wanted, counts)
}
