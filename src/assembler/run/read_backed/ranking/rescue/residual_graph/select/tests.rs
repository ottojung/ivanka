use super::{choose, Candidate};

#[test]
fn graph_paths_still_require_independent_exact_pair_support() {
    let a = vec![b'A'; 1000];
    let b = vec![b'C'; 1000];
    let seqs = vec![a.as_slice(), b.as_slice()];
    let candidates = vec![Candidate {
        seq: b.clone(),
        scaffolds: 1,
    }];
    let mut masks = vec![1; 65];
    masks.extend(vec![2; 25]);
    masks.extend(vec![0; 10]);
    assert_eq!(choose(&seqs, &candidates, &masks), Some((0, 1)));
    masks[65..90].fill(3);
    assert_eq!(choose(&seqs, &candidates, &masks), None);
}
