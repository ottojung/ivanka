//! Clonal and inverted-repeat controls for tolerant junction support.
use super::{bases, internal_support, terminal_copy, trim_with};

#[test]
fn clonal_duplicate_junction_reads_preserve_terminal_copy() {
    let (c, l, o) = terminal_copy();
    let read = c[l - 60..l + 60].to_vec();
    let mut reads = internal_support(&c, l, o);
    reads.extend([read.clone(), read.clone(), read]);
    assert_eq!(trim_with(&c, reads), 0);
}

#[test]
fn inverted_terminal_repeat_is_preserved() {
    let p = bases(350, 11);
    let m = bases(1800, 23);
    let mut inverted = p.clone();
    inverted.reverse();
    for base in &mut inverted {
        *base = match base {
            b'A' => b'T',
            b'T' => b'A',
            b'C' => b'G',
            _ => b'C',
        };
    }
    let t = bases(350, 37);
    let c = [p, m, inverted, t].concat();
    assert_eq!(trim_with(&c, vec![c[100..220].to_vec()]), 0);
}
