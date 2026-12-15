use super::blocks::boundaries;
use super::offset::best;

pub(super) fn piece(seed: u64, len: usize) -> Vec<u8> {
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

#[test]
fn shared_offset_is_recovered() {
    let base = piece(713, 2000);
    let primary = base[300..1700].to_vec();
    assert_eq!(best(&base, &primary), Some((300, primary.clone())));
    assert_eq!(best(&base, &super::rc(&primary)).map(|x| x.0), Some(300));
    assert_eq!(best(&piece(1, 1200), &piece(2, 1200)), None);
    assert_eq!(best(&base, &base[1600..]), None);
}

#[test]
fn boundaries_merge_and_drop_isolated_mismatches() {
    let secondary = piece(991, 3000);
    let mut primary = secondary.clone();
    for i in 100..130 {
        primary[i] = b"ACGT"[(i + 1) % 4];
    }
    primary[1500] = b"ACGT"[(1500 + 1) % 4];
    for i in 2000..2020 {
        primary[i] = b"ACGT"[(i + 1) % 4];
    }
    assert_eq!(boundaries(&secondary, &primary, 0), vec![100, 2000]);
}
