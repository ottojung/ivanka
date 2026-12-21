use super::{collect, Sketch};
#[test]
fn solid_filter_matches_exact_sampled_counts_with_collisions() {
    let mut seqs = Vec::new();
    let mut x = 17391u64;
    for i in 0..200 {
        let a: Vec<_> = (0..180)
            .map(|_| {
                x ^= x << 13;
                x ^= x >> 7;
                x ^= x << 17;
                b"ACGTN"[(x % 5) as usize]
            })
            .collect();
        let b = if i < 17 { vec![b'A'; 150] } else { a.clone() };
        seqs.extend([a, vec![b'T'; 150], b, vec![b'C'; 150]]);
    }
    let mut expected = collect(&seqs, true, false).counts;
    assert!(expected.len() > 1);
    expected.retain(|_, v| *v >= 15);
    let solid = collect(&seqs, false, false);
    assert_eq!((solid.counts, solid.floor), (expected, 15));
}
#[test]
fn saturating_filter_never_excludes_a_solid_key() {
    let mut s = Sketch::new(1);
    for k in 0..100_000 {
        s.add(k);
    }
    for _ in 0..15 {
        s.add(u64::MAX);
    }
    assert!(s.maybe_solid(u64::MAX));
}
#[test]
fn only_a_whole_sample_without_solid_kmers_lowers_the_floor() {
    let read = b"ACGTTGCAAGGCTTACCGATGACCTAGGATCCATGCAAGTCG".to_vec();
    let seqs: Vec<Vec<u8>> = (0..6)
        .flat_map(|_| [read.clone(), vec![], read.clone(), vec![]])
        .collect();
    let thin = collect(&seqs, false, true);
    assert_eq!(thin.floor, 5);
    assert!(!thin.counts.is_empty() && thin.counts.values().all(|&n| n >= 5));
    let residual = collect(&seqs, false, false);
    assert_eq!((residual.counts.len(), residual.floor), (0, 15));
}
