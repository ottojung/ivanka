use super::{augment, Entry};

fn piece(seed: u64, len: usize) -> Vec<u8> {
    let mut state = seed;
    (0..len)
        .map(|_| {
            state ^= state << 13;
            state ^= state >> 7;
            state ^= state << 17;
            b"ACGT"[(state & 3) as usize]
        })
        .collect()
}

fn entries(seqs: &[Vec<u8>]) -> Vec<Entry> {
    seqs.iter()
        .enumerate()
        .map(|(i, s)| (format!(">ivanka_{} len={}", i + 1, s.len()), s.clone()))
        .collect()
}

#[test]
fn two_long_pieces_gain_four_oriented_joins() {
    let (left, right) = (piece(713, 600), piece(991, 700));
    let mut selected = entries(&[left.clone(), right.clone()]);
    augment(&mut selected, 16);
    assert_eq!(selected.len(), 6);
    assert_eq!(selected[0].1, left);
    assert_eq!(selected[1].1, right);
    assert!(selected[2].0.starts_with(">ivanka_pair_join_1 "));
    assert_eq!(selected[2].1.len(), 1300);
}

#[test]
fn single_entry_and_short_piece_are_unchanged() {
    let mut single = entries(&[piece(713, 600)]);
    augment(&mut single, 16);
    assert_eq!(single.len(), 1);
    let mut short = entries(&[piece(713, 600), piece(991, 499)]);
    augment(&mut short, 16);
    assert_eq!(short.len(), 2);
}

#[test]
fn cap_and_existing_join_are_respected() {
    let (left, right) = (piece(713, 600), piece(991, 700));
    let joined: Vec<u8> = [&left[..], &right[..]].concat();
    let mut capped = entries(&[left.clone(), right.clone()]);
    augment(&mut capped, 3);
    assert_eq!(capped.len(), 3);
    let mut present = entries(&[left, right, joined]);
    augment(&mut present, 16);
    assert_eq!(present.len(), 6);
}
