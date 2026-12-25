use super::extend;
use super::{chimera, dna, pair};

fn mosaic() -> (Vec<u8>, Vec<u8>, Vec<u8>) {
    let a = dna(11, 1500);
    let b = dna(29, 1500);
    let parent = [a.as_slice(), b.as_slice()].concat();
    (parent, a, b)
}

#[test]
fn appends_a_divergent_near_copy() {
    let (parent, a, b) = mosaic();
    let c = chimera(&a, &b, 750);
    let seqs = [parent, a, b, c];
    let mut out = pair(&seqs, 1, 2);
    extend(&mut out, &seqs, &[10_000, 500, 400, 300], 1, 2, 16);
    assert_eq!(out.len(), 3);
    assert!(out[2].0.contains("_3 "));
}

#[test]
fn does_not_append_a_copy_of_a_member() {
    let (parent, a, b) = mosaic();
    let c = a.clone();
    let seqs = [parent, a, b, c];
    let mut out = pair(&seqs, 1, 2);
    extend(&mut out, &seqs, &[10_000, 500, 400, 300], 1, 2, 16);
    assert_eq!(out.len(), 2);
}

#[test]
fn does_not_append_a_low_support_near_copy() {
    let (parent, a, b) = mosaic();
    let c = chimera(&a, &b, 750);
    let seqs = [parent, a, b, c];
    let mut out = pair(&seqs, 1, 2);
    extend(&mut out, &seqs, &[10_000, 500, 400, 99], 1, 2, 16);
    assert_eq!(out.len(), 2);
}

#[test]
fn respects_the_max_contigs_cap() {
    let (parent, a, b) = mosaic();
    let c = chimera(&a, &b, 750);
    let seqs = [parent, a, b, c];
    let mut out = pair(&seqs, 1, 2);
    extend(&mut out, &seqs, &[10_000, 500, 400, 300], 1, 2, 2);
    assert_eq!(out.len(), 2);
    extend(&mut out, &seqs, &[10_000, 500, 400, 300], 1, 2, 3);
    assert_eq!(out.len(), 3);
}
