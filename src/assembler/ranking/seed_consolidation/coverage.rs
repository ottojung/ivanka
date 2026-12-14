use super::{rolling_canonical_kmers, HashSet};

// Full containment, not the ordinary 95% redundancy radius: withholding a
// seed extension may not drop any supplied-seed k-mer from the kept union.
pub(super) fn covered(seq: &[u8], retained: &[Vec<u8>]) -> bool {
    let union: HashSet<u64> = retained
        .iter()
        .flat_map(|c| rolling_canonical_kmers(c))
        .collect();
    rolling_canonical_kmers(seq).all(|k| union.contains(&k))
}
