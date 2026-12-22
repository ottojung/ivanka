use super::mutate_left;
use super::pair_prefix::tolerant::summarize_tolerant;
use super::pair_prefix::{summarize, Key};

fn root() -> Key {
    ([0x11; 20], 20, [0x22; 20], 20)
}

fn independent(i: u8) -> Key {
    ([i; 20], 20, [i.wrapping_add(100); 20], 20)
}

fn panels() -> Vec<Vec<Key>> {
    let error = |position| mutate_left(root(), position, b'C');
    let one = error(0);
    let two = mutate_left(one, 1, b'G');
    let chain = vec![root(), one, two];
    let mut jackpot: Vec<Key> = std::iter::repeat_n(root(), 20).collect();
    jackpot.extend((0..3usize).map(error));
    jackpot.extend((0..5u8).map(independent));
    vec![
        jackpot,
        (0..50u8).map(independent).collect(),
        std::iter::repeat_n(root(), 10).collect(),
        std::iter::repeat_n(root(), 8).chain([one]).collect(),
        vec![root(), root()],
        std::iter::repeat_n(root(), 6).chain([one]).collect(),
        std::iter::repeat_n(root(), 6).chain([two]).collect(),
        chain,
        vec![
            ([b'A'; 20], 2, [b'B'; 20], 20),
            ([b'A'; 20], 4, [b'B'; 20], 20),
        ],
        vec![mutate_left(root(), 0, b'N'), mutate_left(root(), 0, b'A')],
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
