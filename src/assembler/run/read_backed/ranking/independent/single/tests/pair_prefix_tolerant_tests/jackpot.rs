use super::ab_row;
use super::mutate_left;
use super::pair_prefix::tolerant::summarize_tolerant;
use super::pair_prefix::{summarize, Key};

fn root() -> Key {
    ([0x11; 20], 20, [0x22; 20], 20)
}

fn error(position: usize, base: u8) -> Key {
    mutate_left(root(), position, base)
}

fn independent(i: u8) -> Key {
    ([i; 20], 20, [i.wrapping_add(100); 20], 20)
}

fn jackpot() -> Vec<Key> {
    let mut keys: Vec<Key> = std::iter::repeat_n(root(), 800).collect();
    keys.extend((0..20usize).map(|position| error(position, b'A')));
    keys.extend((0..20usize).map(|position| error(position, b'C')));
    keys.extend((0..20u8).map(independent));
    keys
}

#[test]
fn jackpot_model_recovers_error_copies() {
    let keys = jackpot();
    let exact = summarize(keys.iter().copied());
    let tolerant = summarize_tolerant(keys.iter().copied());
    assert_eq!(
        (
            exact.pairs,
            exact.distinct,
            exact.max_multiplicity,
            exact.dup5_pairs
        ),
        (860, 61, 800, 800)
    );
    assert_eq!(
        (
            tolerant.pairs,
            tolerant.distinct,
            tolerant.max_multiplicity,
            tolerant.dup5_pairs
        ),
        (860, 21, 840, 840)
    );
    ab_row("A", &exact, &tolerant);
}
