use super::helpers::{haplotype, pair, reads};
use super::{extend_with, ranked};

#[test]
fn contigs_are_ranked_by_support() {
    let a = haplotype(1, 300);
    let b = haplotype(2, 400);
    assert_eq!(ranked(&[a, b], &[1, 5]), vec![1, 0]);
}

#[test]
fn each_success_peels_one_more_contig() {
    let majority = haplotype(1, 800);
    let second = haplotype(2, 800);
    let minority = haplotype(3, 800);
    let mut pairs = Vec::new();
    for p in [&majority, &second] {
        pairs.push(pair(&p[0..150], &p[300..450]));
    }
    pairs.push(pair(&minority[0..150], &minority[300..450]));
    let all = reads(pairs);
    let mut contigs = vec![majority, second];
    let mut support = vec![10, 5];
    let mut calls = 0;
    let added = extend_with(&all, &mut contigs, &mut support, 5, |_, c, s| {
        calls += 1;
        c.push(minority.clone());
        s.push(4);
        Ok(())
    })
    .unwrap();
    assert_eq!((added, calls), (1, 2));
}
