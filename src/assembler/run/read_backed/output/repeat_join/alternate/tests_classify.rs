use super::tests_fixture::{boundary_reads, contig, dna};
use super::{detect, unsupported};

#[test]
fn unsupported_terminal_copy_is_detected() {
    let sequence = contig();
    let (length, offset) = detect::terminal_copy(&sequence).unwrap();
    assert_eq!((length, offset), (200, 1200));
    assert!(unsupported(
        &sequence,
        length,
        offset,
        &boundary_reads(&sequence, false)
    ));
}

#[test]
fn supported_terminal_junction_is_retained() {
    let sequence = contig();
    let (length, offset) = detect::terminal_copy(&sequence).unwrap();
    assert!(!unsupported(
        &sequence,
        length,
        offset,
        &boundary_reads(&sequence, true)
    ));
}

#[test]
fn plain_contig_has_no_terminal_copy() {
    assert!(detect::terminal_copy(&dna(1600, 7)).is_none());
}
