use super::ab_row;
use super::mutate_left;
use super::pair_prefix::tolerant::summarize_tolerant;
use super::pair_prefix::{summarize, Key};

fn root() -> Key {
    ([0x11; 20], 20, [0x22; 20], 20)
}

#[test]
fn low_depth_stays_below_the_threshold() {
    let mut keys: Vec<Key> = std::iter::repeat_n(root(), 8).collect();
    keys.push(mutate_left(root(), 0, b'C'));
    let exact = summarize(keys.iter().copied());
    let tolerant = summarize_tolerant(keys.iter().copied());
    assert_eq!(
        (tolerant.pairs, tolerant.distinct, tolerant.max_multiplicity),
        (9, 1, 9)
    );
    assert!(tolerant.low_depth() && !tolerant.amplified());
    assert!(exact.low_depth() && !exact.amplified());
    assert_eq!(exact.max_multiplicity, 8);
    ab_row("D", &exact, &tolerant);
}
