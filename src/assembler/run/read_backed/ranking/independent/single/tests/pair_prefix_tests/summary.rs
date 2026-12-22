use super::pair_prefix::{summarize, Key, AMPLIFIED_AT, DUP_FLOOR};

fn key(tag: u8) -> Key {
    ([tag; 20], 20, [tag.wrapping_add(1); 20], 20)
}

fn repeats(key: Key, n: usize) -> impl Iterator<Item = Key> {
    std::iter::repeat_n(key, n)
}

#[test]
fn copies_of_one_endpoint_pair_are_one_key() {
    let s = summarize(repeats(key(1), 8));
    assert_eq!((s.pairs, s.distinct, s.max_multiplicity), (8, 1, 8));
    assert_eq!(s.dup5_pairs, 8);
    assert_eq!(s.dup5_fraction(), 1.0);
    assert!(!s.amplified());
}

#[test]
fn dup5_starts_at_five() {
    assert_eq!(summarize(repeats(key(1), DUP_FLOOR - 1)).dup5_pairs, 0);
    assert_eq!(summarize(repeats(key(1), DUP_FLOOR)).dup5_pairs, DUP_FLOOR);
}

#[test]
fn low_depth_boundary_is_exact() {
    let below = summarize(repeats(key(1), AMPLIFIED_AT - 1));
    assert!(below.low_depth() && !below.amplified());
    let at = summarize(repeats(key(1), AMPLIFIED_AT));
    assert!(!at.low_depth() && at.amplified());
}

#[test]
fn independent_keys_keep_unit_multiplicity() {
    let s = summarize([key(1), key(2), key(3)].into_iter());
    assert_eq!((s.pairs, s.distinct, s.max_multiplicity), (3, 3, 1));
}

#[test]
fn empty_summary_is_zero_and_not_amplified() {
    let s = summarize(std::iter::empty());
    assert_eq!(
        (s.pairs, s.distinct, s.max_multiplicity, s.dup5_pairs),
        (0, 0, 0, 0)
    );
    assert_eq!(s.dup5_fraction(), 0.0);
    assert!(!s.amplified() && s.low_depth());
}
