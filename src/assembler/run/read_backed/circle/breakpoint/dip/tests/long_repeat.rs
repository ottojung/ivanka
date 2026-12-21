//! A linear genome R-U-R whose terminal repeat (300 nt) is longer than every
//! read and fragment: the walk goes around R onto its own start. No read or
//! fragment rejects any junction, yet the overlap must not be reported twice.
use super::helpers::{haplotype, reads};

#[test]
fn a_repeat_longer_than_fragments_opens_without_a_duplicated_overlap() {
    let (r, u) = (haplotype(5, 300), haplotype(6, 3700));
    let genome = [&r[..], &u[..], &r[..]].concat();
    let reads = reads(&genome, false);
    let core = [&u[1000..], &r[..], &u[..1000]].concat();
    let walked = [&core[..], &core[..300]].concat();
    let depth = vec![10u32; walked.len() - 30];
    let opened = super::super::super::super::repair(&walked, &depth, &reads);
    let (linear, _) = opened.expect("the cycle opens");
    assert_eq!(linear.len(), core.len(), "the overlap is dropped once");
    let doubled = [&core[..], &core[..]].concat();
    assert!(doubled
        .windows(linear.len())
        .any(|w| w == linear.as_slice()));
}
