//! Imperfect spanning reads must still preserve genuine terminal copies.
use super::{internal_support, terminal_copy, trim_with};

#[test]
fn one_mismatch_junction_read_preserves_terminal_copy() {
    let (c, l, o) = terminal_copy();
    let mut read = c[l - 60..l + 60].to_vec();
    read[60] = if read[60] == b'A' { b'C' } else { b'A' };
    let mut reads = internal_support(&c, l, o);
    reads.push(read);
    assert_eq!(trim_with(&c, reads), 0);
}

#[test]
fn one_indel_junction_read_preserves_terminal_copy() {
    let (c, l, o) = terminal_copy();
    let mut read = c[l - 60..l + 60].to_vec();
    read.insert(60, b'A');
    let mut reads = internal_support(&c, l, o);
    reads.push(read);
    assert_eq!(trim_with(&c, reads), 0);
}

#[test]
fn junction_read_beyond_edit_budget_is_not_support() {
    let (c, l, o) = terminal_copy();
    let mut read = c[l - 60..l + 60].to_vec();
    for at in [20, 45, 95] {
        read[at] = if read[at] == b'A' { b'C' } else { b'A' };
    }
    let mut reads = internal_support(&c, l, o);
    reads.push(read);
    assert_eq!(trim_with(&c, reads), l);
}
