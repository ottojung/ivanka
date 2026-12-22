use super::mutate_left;
use super::pair_prefix::tolerant::summarize_tolerant;
use super::pair_prefix::{summarize, Key};

fn root() -> Key {
    ([b'A'; 20], 20, [b'B'; 20], 20)
}

fn error(position: usize, base: u8) -> Key {
    mutate_left(root(), position, base)
}

#[test]
fn one_base_error_joins_the_cluster() {
    let keys: Vec<Key> = std::iter::repeat_n(root(), 5)
        .chain([error(0, b'C')])
        .collect();
    let exact = summarize(keys.iter().copied());
    let tolerant = summarize_tolerant(keys.iter().copied());
    assert_eq!(
        (exact.pairs, exact.distinct, exact.max_multiplicity),
        (6, 2, 5)
    );
    assert_eq!(
        (tolerant.pairs, tolerant.distinct, tolerant.max_multiplicity),
        (6, 1, 6)
    );
}

#[test]
fn two_base_error_stays_apart() {
    let two = mutate_left(mutate_left(root(), 0, b'C'), 1, b'G');
    let keys: Vec<Key> = std::iter::repeat_n(root(), 5).chain([two]).collect();
    let exact = summarize(keys.iter().copied());
    let tolerant = summarize_tolerant(keys.iter().copied());
    assert_eq!((exact.distinct, exact.max_multiplicity), (2, 5));
    assert_eq!((tolerant.distinct, tolerant.max_multiplicity), (2, 5));
}

#[test]
fn chain_merges_through_a_bridge() {
    let a = root();
    let b = mutate_left(a, 0, b'C');
    let c = mutate_left(b, 1, b'G');
    let exact = summarize([a, b, c].into_iter());
    let tolerant = summarize_tolerant([a, b, c].into_iter());
    assert_eq!((exact.distinct, exact.max_multiplicity), (3, 1));
    assert_eq!((tolerant.distinct, tolerant.max_multiplicity), (1, 3));
}
