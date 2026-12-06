use super::rolling_canonical_kmers;
use std::collections::HashSet;

// Near-contained duplicates are overlong partials, not mosaic haplotypes.
// Genuine second strains keep novel 31-mers even when related. Reference-blind.
pub(super) fn distinct(a_seq: &[u8], b_seq: &[u8]) -> bool {
    let a: HashSet<u64> = rolling_canonical_kmers(a_seq).collect();
    let b: HashSet<u64> = rolling_canonical_kmers(b_seq).collect();
    if a.is_empty() || b.is_empty() {
        return false;
    }
    let shared = a.intersection(&b).count();
    shared * 100 < a.len().min(b.len()) * 95
}
