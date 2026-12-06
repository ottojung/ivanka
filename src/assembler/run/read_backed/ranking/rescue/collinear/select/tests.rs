use super::{choose, Fit};

#[test]
fn mismatch_retention_does_not_accept_missing_pairs() {
    let seqs = vec![vec![b'A'; 2000], vec![b'A'; 1000], vec![b'C'; 1000]];
    let candidates = vec![(
        1,
        2,
        Fit {
            union: 90,
            smaller: 40,
            ..Fit::default()
        },
    )];
    let mut rows = vec![([0u8; 16], true); 90];
    let mut c = [5u8; 16];
    c[0] = 0;
    c[1] = 2;
    rows.extend(vec![(c, true); 5]);
    c[1] = 5;
    rows.extend(vec![(c, true); 5]);
    assert_eq!(choose(&seqs, &candidates, &rows), Some((1, 2)));
    rows[94].0[1] = 5;
    assert_eq!(choose(&seqs, &candidates, &rows), None);
}
