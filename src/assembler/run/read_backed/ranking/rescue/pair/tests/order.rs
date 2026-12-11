use super::extend;
use super::{chimera, dna, pair};

#[test]
fn higher_support_is_appended_first() {
    let a = dna(11, 1500);
    let b = dna(29, 1500);
    let parent = [a.as_slice(), b.as_slice()].concat();
    let c = chimera(&a, &b, 750);
    let d = chimera(&b, &a, 750);
    let seqs = [parent, a, b, c, d];
    let mut out = pair(&seqs, 1, 2);
    extend(&mut out, &seqs, &[10_000, 500, 400, 300, 600], 1, 2, 16);
    assert_eq!(out.len(), 4);
    assert!(out[2].0.contains("_4 "));
    assert!(out[3].0.contains("_3 "));
}

#[test]
fn near_identical_candidates_are_appended_once() {
    let a = dna(11, 1500);
    let b = dna(29, 1500);
    let parent = [a.as_slice(), b.as_slice()].concat();
    let c = chimera(&a, &b, 750);
    let d = chimera(&a, &b, 751);
    let seqs = [parent, a, b, c, d];
    let mut out = pair(&seqs, 1, 2);
    extend(&mut out, &seqs, &[10_000, 500, 400, 300, 600], 1, 2, 16);
    assert_eq!(out.len(), 3);
    assert!(out[2].0.contains("_4 "));
}
