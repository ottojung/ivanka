use super::*;

// Champion behaviour with the minimality feature off: an exact duplicate that
// is also an auditable Hamming-1 neighbour of another contig is kept.
#[cfg(not(feature = "exact-duplicate-minimality-experiment"))]
#[test]
fn exact_duplicate_unauditable_is_kept_without_the_minimality_feature() {
    let a = path(0x0bad_c0de_0000_0027, 310);
    let mut b = a.clone();
    b[5] = if b[5] == b'A' { b'C' } else { b'A' };
    let sampled = sampled(&b);
    let (kept, _) = select_supported_contigs_with_kmers(
        vec![a.clone(), b, a],
        vec![600, 300, 150],
        16,
        0,
        &sampled,
        None,
    );
    assert_eq!(kept.len(), 3);
}
