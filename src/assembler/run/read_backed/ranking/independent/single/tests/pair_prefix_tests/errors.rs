use super::pair_prefix::{summarize, Key};

fn key(tag: u8) -> Key {
    ([tag; 20], 20, [tag.wrapping_add(1); 20], 20)
}

#[test]
fn one_base_error_splits_a_cluster() {
    let mut error = key(1);
    error.0[0] ^= 1;
    let copies = std::iter::repeat_n(key(1), 5);
    let s = summarize(copies.chain([error]));
    assert_eq!((s.distinct, s.max_multiplicity, s.dup5_pairs), (2, 5, 5));
    assert!(!s.amplified());
}
