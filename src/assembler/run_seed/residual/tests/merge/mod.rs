pub(super) use super::helpers::{haplotype, pair, reads};
pub(super) use super::novel;
pub(super) use super::redundant;

mod admission;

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

#[cfg(feature = "haplotype-owner-experiment")]
#[test]
fn merge_tests_each_owner_not_the_union() {
    // Two contigs together cover split; neither covers it alone.
    let a = haplotype(1, 600);
    let b = haplotype(2, 600);
    let mut split = a[..200].to_vec();
    split.extend_from_slice(&b[..200]);
    split.extend(haplotype(3, 100));
    let all = reads(vec![]);
    let mut contigs = vec![a, b];
    let mut support = vec![10, 10];
    let added = novel(&all, &mut contigs, &mut support, vec![split], vec![9]);
    assert_eq!(added, 1);
    assert_eq!(contigs.len(), 3);
    assert_eq!(support, vec![10, 10, 9]);
}
