//! A linear genome R-U-R whose terminal repeat (R) is longer than every
//! read and fragment: the walk goes around R onto its own start. No read or
//! fragment rejects any junction, yet the overlap must not be reported twice.
//!
//! R covers the whole repair window, including repeats longer than the
//! rotation window (a proviral HIV LTR is about 634 bp).
use super::helpers::{haplotype, reads};

fn opened(repeat: usize) -> Option<(usize, usize)> {
    let (r, u) = (haplotype(5, repeat), haplotype(6, 3700));
    let genome = [&r[..], &u[..], &r[..]].concat();
    let reads = reads(&genome, false);
    let core = [&u[1000..], &r[..], &u[..1000]].concat();
    let walked = [&core[..], &core[..repeat]].concat();
    let depth = vec![10u32; walked.len() - 30];
    let (linear, _) = super::super::super::super::repair(&walked, &depth, &reads)?;
    Some((core.len(), linear.len()))
}

#[test]
fn a_repeat_longer_than_fragments_opens_without_a_duplicated_overlap() {
    for repeat in [256, 300, 500, 634, 700, 1024] {
        let (core, linear) =
            opened(repeat).unwrap_or_else(|| panic!("repeat {repeat}: the cycle opens"));
        assert_eq!(linear, core, "repeat {repeat}: the overlap is dropped once");
    }
}

#[test]
fn a_contig_without_a_terminal_repeat_is_not_opened() {
    let u = haplotype(6, 3700);
    let reads = reads(&u, false);
    let depth = vec![10u32; u.len() - 30];
    assert!(super::super::super::super::repair(&u, &depth, &reads).is_none());
}
