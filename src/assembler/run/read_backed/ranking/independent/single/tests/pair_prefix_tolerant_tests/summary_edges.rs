use super::mutate_left;
use super::pair_prefix::tolerant::{summarize_tolerant, Summary as TolerantSummary};
use super::pair_prefix::{summarize, Key};

fn root() -> Key {
    ([b'A'; 20], 20, [b'B'; 20], 20)
}

#[test]
fn empty_input_is_zero_and_not_amplified() {
    let exact = summarize(std::iter::empty());
    let tolerant = summarize_tolerant(std::iter::empty());
    assert_eq!(
        (exact.pairs, exact.distinct, exact.max_multiplicity),
        (0, 0, 0)
    );
    assert_eq!(tolerant, TolerantSummary::default());
    assert!(tolerant.low_depth() && !tolerant.amplified());
    assert_eq!(tolerant.dup5_fraction(), 0.0);
}

#[test]
fn dup5_counts_whole_components() {
    let error = mutate_left(root(), 0, b'C');
    let mut keys: Vec<Key> = std::iter::repeat_n(root(), 4).collect();
    keys.extend([error, error]);
    keys.push(([b'T'; 20], 20, [b'G'; 20], 20));
    let tolerant = summarize_tolerant(keys.iter().copied());
    assert_eq!(
        (
            tolerant.distinct,
            tolerant.max_multiplicity,
            tolerant.dup5_pairs
        ),
        (2, 6, 6)
    );
    assert_eq!(tolerant.dup5_fraction(), 6.0 / 7.0);
}
