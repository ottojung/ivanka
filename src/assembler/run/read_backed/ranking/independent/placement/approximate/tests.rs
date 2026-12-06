use super::{pair, Index};

#[test]
fn bounded_placements_and_inward_span() {
    let mut state = 42u64;
    let seq: Vec<_> = (0..3000)
        .map(|_| {
            state = state.wrapping_mul(6364136223846793005).wrapping_add(1);
            b"ACGT"[(state >> 62) as usize]
        })
        .collect();
    let idx = Index::new(&seq);
    let mut r = seq[100..200].to_vec();
    for i in [10, 40] {
        r[i] = if r[i] == b'A' { b'C' } else { b'A' };
    }
    assert!(idx.positions(&r).contains(&(100, 2)));
    let a = idx.positions(&r);
    let b = idx.positions(&seq[300..400]);
    assert_eq!(pair::cost(&a, &b, 100), 2);
    assert_eq!(pair::cost(&b, &a, 100), 5);
    assert_eq!(pair::cost(&a, &idx.positions(&seq[2500..2600]), 100), 5);
}
