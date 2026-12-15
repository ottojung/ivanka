use super::*;

// A local two-base periodic context makes windows two bases apart identical.
// Six spanning windows then carry only two distinct 31-mers, so the repeated
// windows must not satisfy the three-distinct-witness floor.
#[test]
fn repeated_context_is_not_three_distinct_witnesses() {
    let mut seq = vec![b'G'; 200];
    for (i, base) in seq.iter_mut().take(36).enumerate() {
        *base = if i % 2 == 0 { b'A' } else { b'C' };
    }
    let mut parent = seq.clone();
    parent[5] = b'G';
    let sampled = sampled(&seq);
    let (kept, variants) = select_supported_contigs_with_kmers(
        vec![parent, seq],
        vec![300, 150],
        16,
        0,
        &sampled,
        None,
    );
    assert_eq!((kept.len(), variants.len()), (1, 0));
}
