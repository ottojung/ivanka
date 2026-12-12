use super::collect;

pub(super) fn genome(len: usize) -> Vec<u8> {
    let mut state = 0x9E37_79B9_7F4A_7C15u64;
    (0..len)
        .map(|_| {
            state ^= state << 13;
            state ^= state >> 7;
            state ^= state << 17;
            b"ACGT"[(state & 3) as usize]
        })
        .collect()
}

pub(super) fn rc(seq: &[u8]) -> Vec<u8> {
    seq.iter()
        .rev()
        .map(|&b| match b {
            b'A' => b'T',
            b'C' => b'G',
            b'G' => b'C',
            b'T' => b'A',
            other => other,
        })
        .collect()
}

pub(super) fn pair(first: &[u8], second: &[u8]) -> Vec<Vec<u8>> {
    // Only the original mates at chunk positions 0 and 2 are sampled.
    [first, first, second, second]
        .iter()
        .map(|s| s.to_vec())
        .collect()
}

#[test]
fn strand_flipped_copies_of_one_fragment_share_one_coordinate() {
    let genome = genome(1000);
    let (start, insert, read) = (200usize, 270usize, 150usize);
    let first = genome[start..start + read].to_vec();
    let second = rc(&genome[start + insert - read..start + insert]);
    let seqs = [pair(&first, &second), pair(&second, &first)].concat();
    let coordinates = collect(&seqs, &[0, 0]);
    assert!(!coordinates.support.is_empty());
    assert!(
        coordinates.support.values().all(|e| e.len() == 1)
            && coordinates.copies.values().all(|&c| c == 2)
    );
    assert!(coordinates
        .support
        .keys()
        .all(|&k| !coordinates.admissible(k)));
}
