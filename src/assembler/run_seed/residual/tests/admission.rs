use super::helpers::{haplotype, pair, reads};
use super::novel;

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
