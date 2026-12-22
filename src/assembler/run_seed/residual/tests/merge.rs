use super::helpers::{haplotype, pair, reads};
use super::{novel, redundant};
use std::collections::HashSet;

#[test]
fn merge_keeps_only_novel_sequence() {
    let first = haplotype(1, 1000);
    let mut extended = first.clone();
    extended.extend(haplotype(3, 300));
    // One read spans the extension junction so the shared prefix is trusted.
    let all = reads(vec![pair(&extended[925..1075], &haplotype(4, 150))]);
    let mut contigs = vec![first.clone()];
    let mut support = vec![10];
    let duplicate = novel(&all, &mut contigs, &mut support, vec![first], vec![9]);
    assert_eq!(duplicate, 0);
    let extension = novel(&all, &mut contigs, &mut support, vec![extended], vec![8]);
    assert_eq!(extension, 1);
    let distinct = novel(
        &all,
        &mut contigs,
        &mut support,
        vec![haplotype(2, 900)],
        vec![7],
    );
    assert_eq!(distinct, 1);
    assert_eq!(contigs.len(), 3);
    assert_eq!(support, vec![10, 8, 7]);
}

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
