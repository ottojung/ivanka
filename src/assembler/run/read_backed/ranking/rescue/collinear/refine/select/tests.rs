use super::{choose, cost, Fit};

#[test]
fn rejects_refinement_that_discards_read_support() {
    let seqs = vec![vec![b'A'; 1000]; 4];
    let alts = vec![(
        2,
        3,
        Fit {
            union: 95,
            smaller: 45,
            ..Fit::default()
        },
    )];
    let mut rows = vec![([0u8; 16], true); 100];
    for r in &mut rows[..5] {
        r.0[2] = 1;
        r.0[3] = 1;
    }
    assert_eq!(cost(&rows, 2, 3), (5, 0));
    assert_eq!(choose(&seqs, &alts, &rows, (0, 1)), Some((2, 3)));
    rows[5].0[2] = 1;
    rows[5].0[3] = 1;
    assert_eq!(choose(&seqs, &alts, &rows, (0, 1)), None);
}
