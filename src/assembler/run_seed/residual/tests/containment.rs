use super::helpers::{haplotype, pair, reads};
use super::{rc, residual, Filter};

#[test]
fn exact_containment_accepts_both_orientations() {
    let contig = haplotype(1, 400);
    let filter = Filter::new(std::slice::from_ref(&contig));
    let inside = &contig[100..250];
    assert!(filter.contains(inside));
    assert!(filter.contains(&rc(inside)));
    assert!(!filter.contains(&haplotype(2, 150)));
}

#[test]
fn only_fully_explained_pairs_are_dropped() {
    let contig = haplotype(1, 400);
    let filter = Filter::new(std::slice::from_ref(&contig));
    let explained = pair(&contig[10..160], &contig[200..350]);
    let partial = pair(&contig[10..160], &haplotype(2, 150));
    let all = reads(vec![explained, partial]);
    assert_eq!(residual(&all, &filter).len(), 4);
}
