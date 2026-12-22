use super::ab_row;
use super::pair_prefix::tolerant::summarize_tolerant;
use super::pair_prefix::{summarize, Key};

fn root() -> Key {
    ([0x11; 20], 20, [0x22; 20], 20)
}

fn independent(i: u8) -> Key {
    ([i; 20], 20, [i.wrapping_add(100); 20], 20)
}

#[test]
fn diverse_haplotypes_do_not_merge() {
    let keys: Vec<Key> = (0..50u8).map(independent).collect();
    let exact = summarize(keys.iter().copied());
    let tolerant = summarize_tolerant(keys.iter().copied());
    ab_row("B", &exact, &tolerant);
    assert_eq!(
        (exact.pairs, exact.distinct, exact.max_multiplicity),
        (50, 50, 1)
    );
    assert_eq!(
        (tolerant.pairs, tolerant.distinct, tolerant.max_multiplicity),
        (50, 50, 1)
    );
    assert_eq!(tolerant.dup5_pairs, 0);
}

#[test]
fn repeats_are_unchanged() {
    let keys: Vec<Key> = std::iter::repeat_n(root(), 200).collect();
    let exact = summarize(keys.iter().copied());
    let tolerant = summarize_tolerant(keys.iter().copied());
    ab_row("C", &exact, &tolerant);
    assert_eq!(
        (exact.pairs, exact.distinct, exact.max_multiplicity),
        (200, 1, 200)
    );
    assert_eq!(exact.dup5_pairs, 200);
    assert_eq!(
        (tolerant.pairs, tolerant.distinct, tolerant.max_multiplicity),
        (200, 1, 200)
    );
    assert_eq!(tolerant.dup5_pairs, 200);
}
