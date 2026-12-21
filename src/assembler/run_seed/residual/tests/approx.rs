use super::helpers::{errors, haplotype};
use super::{rc, Filter};

#[test]
fn one_percent_error_is_still_explained() {
    let contig = haplotype(1, 600);
    let filter = Filter::new(std::slice::from_ref(&contig));
    assert!(filter.approx(&errors(&contig[200..350], 1)));
    assert!(filter.approx(&errors(&contig[200..350], 2)));
}

#[test]
fn two_percent_is_the_budget() {
    let contig = haplotype(1, 600);
    let filter = Filter::new(std::slice::from_ref(&contig));
    assert!(filter.approx(&errors(&contig[200..350], 3)));
    assert!(!filter.approx(&errors(&contig[200..350], 4)));
}

#[test]
fn leading_ns_are_wildcards() {
    let contig = haplotype(1, 600);
    let filter = Filter::new(std::slice::from_ref(&contig));
    let read = [vec![b'N'; 12], contig[200..338].to_vec()].concat();
    assert!(filter.approx(&read));
    assert!(!filter.approx(&[vec![b'N'; 12], errors(&contig[200..338], 4)].concat()));
}

#[test]
fn both_orientations_are_tested() {
    let contig = haplotype(1, 600);
    let filter = Filter::new(std::slice::from_ref(&contig));
    let read = rc(&errors(&contig[200..350], 2));
    assert!(!filter.approx(&read));
    assert!(filter.approx(&rc(&read)));
}

#[test]
fn contig_ns_are_not_explained() {
    let mut contig = haplotype(1, 600);
    let read = contig[200..350].to_vec();
    contig[260..266].fill(b'N');
    let filter = Filter::new(std::slice::from_ref(&contig));
    assert!(!filter.approx(&read));
}

#[test]
fn short_needles_scan_without_seeds() {
    let contig = haplotype(1, 600);
    let filter = Filter::new(std::slice::from_ref(&contig));
    assert!(filter.approx(&contig[200..240]));
    assert!(!filter.approx(&errors(&contig[200..240], 1)));
}
