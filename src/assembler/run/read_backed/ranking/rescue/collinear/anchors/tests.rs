use super::{chain, coverage, rc, related};

#[test]
fn chain_requires_distributed_collinear_anchors() {
    let pts = vec![(0, 0), (1, 1), (2, 2), (3, 100), (4, 3), (5, 4)];
    assert_eq!(
        chain::longest(&pts),
        vec![(0, 0), (1, 1), (2, 2), (4, 3), (5, 4)]
    );
    let dense: Vec<_> = (0..986).map(|i| (i, i)).collect();
    assert!(coverage::distributed(&dense, 1000, 1000));
    let terminal: Vec<_> = (0..300).map(|i| (i, i)).collect();
    assert!(!coverage::distributed(&terminal, 1000, 1000));
}

#[test]
fn reverse_orientation_and_unrelated_repeats() {
    let mut state = 123456789u64;
    let a: Vec<_> = (0..1000)
        .map(|_| {
            state = state.wrapping_mul(6364136223846793005).wrapping_add(1);
            b"ACGT"[(state >> 62) as usize]
        })
        .collect();
    assert!(related(&a, &rc(&a)));
    assert!(!related(&a, &vec![b'A'; 1000]));
}
