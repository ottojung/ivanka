use super::helpers::{haplotype, pair, reads};
use super::novel;
use super::redundant;
use std::collections::HashSet;

#[test]
fn union_coverage_is_not_redundancy_but_one_path_is() {
    // Two half-overlapping paths cover the candidate together, yet neither
    // represents more than the predeclared single-path share.
    let keys: HashSet<u64> = (0..100).collect();
    let halves = [HashSet::from_iter(0..60), HashSet::from_iter(40..100)];
    assert!(!redundant(&keys, &halves));
    let one = [HashSet::from_iter(0..60), HashSet::from_iter(0..96)];
    assert!(redundant(&keys, &one));
}

#[test]
fn residual_admits_one_best_supported_phase_distinct_path() {
    let first = haplotype(1, 1000);
    let (second, third) = (haplotype(2, 1000), haplotype(3, 1000));
    let all = reads(vec![pair(&second[900..1000], &third[900..1000])]);
    let mut contigs = vec![first.clone()];
    let mut support = vec![10];
    let added = novel(
        &all,
        &mut contigs,
        &mut support,
        vec![second, third.clone()],
        vec![7, 9],
    );
    assert_eq!(added, 1);
    assert_eq!((contigs[0].clone(), contigs[1].clone()), (first, third));
    assert_eq!(support, vec![10, 9]);
}

#[test]
fn residual_never_replaces_or_duplicates_an_existing_contig() {
    let first = haplotype(1, 1000);
    let all = reads(vec![pair(&first[900..1000], &haplotype(4, 100))]);
    let mut contigs = vec![first.clone()];
    let mut support = vec![10];
    let added = novel(
        &all,
        &mut contigs,
        &mut support,
        vec![first.clone()],
        vec![99],
    );
    assert_eq!(added, 0);
    assert_eq!((contigs, support), (vec![first], vec![10]));
}

#[test]
fn two_true_diverse_haplotypes_are_not_redundant() {
    let key = |s: &[u8]| -> HashSet<u64> {
        s.windows(8)
            .map(|w| u64::from_be_bytes(w.try_into().unwrap()))
            .collect()
    };
    assert!(!redundant(
        &key(&haplotype(5, 800)),
        &[key(&haplotype(6, 800))]
    ));
}
