use super::keep;
use super::tests::{genome, masks};

#[test]
fn the_longest_contig_stays_even_when_two_pieces_cover_it() {
    let (p, x, y) = (genome(9000, 6), genome(800, 7), genome(800, 8));
    let left = [&x[..], &p[..5000]].concat();
    let right = [&p[4000..], &y[..]].concat();
    let none = || masks(&[(0b011, 50), (0b101, 50)]);
    assert_eq!(keep(&[&p, &left, &right], none), [true, true, true]);
}

#[test]
fn a_contig_inside_one_other_or_with_new_words_stays() {
    let a = genome(2000, 3);
    let mut variant = a.clone();
    variant[1000] = if a[1000] == b'A' { b'C' } else { b'A' };
    let ask = || panic!("not asked");
    assert_eq!(keep(&[&a, &a], ask), [true, true]);
    assert_eq!(keep(&[&a, &variant], ask), [true, true]);
    assert_eq!(keep(&[&a[..1500], &a], ask), [true, true]);
    assert_eq!(keep(&[b"ACGT", b"ACGT"], ask), [true, true]);
}
