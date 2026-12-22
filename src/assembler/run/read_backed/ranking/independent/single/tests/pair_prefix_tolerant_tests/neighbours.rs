use super::mutate_left;
use super::pair_prefix::tolerant::summarize_tolerant;
use super::pair_prefix::{key, summarize, Key};

fn root() -> Key {
    ([b'A'; 20], 20, [b'B'; 20], 20)
}

#[test]
fn mate_swap_shares_the_component() {
    let pair = |left: &[u8], right: &[u8]| {
        vec![left.to_vec(), left.to_vec(), right.to_vec(), right.to_vec()]
    };
    let forward = key(&pair(b"ACGT", b"TTTT"));
    let swapped = key(&pair(b"TTTT", b"ACGT"));
    let exact = summarize([forward, swapped].into_iter());
    let tolerant = summarize_tolerant([forward, swapped].into_iter());
    assert_eq!((exact.distinct, exact.max_multiplicity), (1, 2));
    assert_eq!((tolerant.distinct, tolerant.max_multiplicity), (1, 2));
}

#[test]
fn short_prefix_never_joins_a_longer_one() {
    let short = (
        [
            b'A', b'C', 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
        ],
        2,
        [b'B'; 20],
        20,
    );
    let long = (
        [
            b'A', b'C', b'G', b'T', 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
        ],
        4,
        [b'B'; 20],
        20,
    );
    let tolerant = summarize_tolerant([short, long].into_iter());
    assert_eq!((tolerant.distinct, tolerant.max_multiplicity), (2, 1));
}

#[test]
fn non_acgt_substitution_joins() {
    let unknown = mutate_left(root(), 0, b'N');
    let called = mutate_left(root(), 0, b'A');
    let tolerant = summarize_tolerant([unknown, called].into_iter());
    assert_eq!((tolerant.distinct, tolerant.max_multiplicity), (1, 2));
}
