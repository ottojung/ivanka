use super::{collect, sampled, Sketch};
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
    let mut s = Sketch::new(1, 15);
    for k in 0..100_000 {
        s.add(k);
    }
    for _ in 0..15 {
        s.add(u64::MAX);
    }
    assert!(s.maybe_solid(u64::MAX));
}
#[test]
fn the_first_50000_pairs_are_sampled() {
    let pair = |i: u8| vec![vec![i], vec![0], vec![i, i], vec![0]];
    let seqs: Vec<Vec<u8>> = (0..50_001).flat_map(|i| pair((i % 251) as u8)).collect();
    // The two mates of each of the first 50,000 pairs; the 50,001st is left out.
    assert_eq!(sampled(&seqs).count(), 100_000);
    assert_eq!(
        sampled(&seqs[..8]).collect::<Vec<_>>(),
        [&[0][..], &[0, 0], &[1], &[1, 1]]
    );
}
