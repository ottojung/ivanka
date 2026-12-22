use super::pair_prefix::tolerant::summarize_tolerant;
use super::pair_prefix::{summarize, Key};

fn root() -> Key {
    ([0x11; 20], 20, [0x22; 20], 20)
}

fn error(position: usize, base: u8) -> Key {
    let mut key = root();
    key.0[position] = base;
    key
}

fn independent(i: u8) -> Key {
    ([i; 20], 20, [i.wrapping_add(100); 20], 20)
}

fn panels() -> Vec<Vec<Key>> {
    let mut jackpot: Vec<Key> = std::iter::repeat_n(root(), 20).collect();
    jackpot.extend((0..3usize).map(|position| error(position, b'A')));
    jackpot.extend((0..5u8).map(independent));
    let low_depth: Vec<Key> = std::iter::repeat_n(root(), 8)
        .chain([error(0, b'A')])
        .collect();
    vec![
        jackpot,
        (0..50u8).map(independent).collect(),
        std::iter::repeat_n(root(), 10).collect(),
        low_depth,
        Vec::new(),
    ]
}

#[test]
fn result_is_independent_of_key_order() {
    for keys in panels() {
        assert_eq!(
            summarize(keys.iter().copied()),
            summarize(keys.iter().rev().copied())
        );
        assert_eq!(
            summarize_tolerant(keys.iter().copied()),
            summarize_tolerant(keys.iter().rev().copied())
        );
    }
}
