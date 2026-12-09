//! Genuine biological repeats must survive the read-support veto.
use super::{bases, circle, from_sequences};

fn terminal_copy(prefix: usize, middle: usize) -> (Vec<u8>, usize, usize) {
    let p = bases(prefix, 11);
    let m = bases(middle, 23);
    let t = bases(350, 37);
    let c = [p.clone(), m, p, t].concat();
    (c, prefix, prefix + middle)
}

#[test]
fn genuine_ltr_junctions_preserve_terminal_copy() {
    let (c, l, o) = terminal_copy(350, 1800);
    let reads = from_sequences(vec![
        c[l - 60..l + 60].to_vec(),
        c[o - 60..o + 60].to_vec(),
        c[o + l - 60..o + l + 60].to_vec(),
    ]);
    assert_eq!(circle::terminal_prefix_trim(&c, &reads), 0);
}

#[test]
fn terminal_support_alone_preserves_terminal_copy() {
    let (c, l, _) = terminal_copy(350, 1800);
    let reads = from_sequences(vec![c[l - 60..l + 60].to_vec()]);
    assert_eq!(circle::terminal_prefix_trim(&c, &reads), 0);
}

#[test]
fn tandem_duplicate_is_preserved() {
    let unit = bases(1500, 71);
    let c = [unit.clone(), unit].concat();
    let reads = from_sequences(vec![c[1440..1560].to_vec()]);
    assert_eq!(circle::terminal_prefix_trim(&c, &reads), 0);
}

#[test]
fn short_middle_is_preserved() {
    let (c, l, o) = terminal_copy(350, 600);
    let reads = from_sequences(vec![
        c[o - 60..o + 60].to_vec(),
        c[o + l - 60..o + l + 60].to_vec(),
    ]);
    assert_eq!(circle::terminal_prefix_trim(&c, &reads), 0);
}
