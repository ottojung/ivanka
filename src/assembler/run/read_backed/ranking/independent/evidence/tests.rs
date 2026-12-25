use super::{cost_rows, masks, relaxed_masks, Reads};

fn rc(seq: &[u8]) -> Vec<u8> {
    let flip = |b: &u8| match b {
        b'A' => b'T',
        b'T' => b'A',
        b'C' => b'G',
        _ => b'C',
    };
    seq.iter().rev().map(flip).collect()
}
fn sequence(mut x: u64) -> Vec<u8> {
    let mut next = || {
        x ^= x << 13;
        x ^= x >> 7;
        x ^= x << 17;
        b"ACGT"[(x & 3) as usize]
    };
    (0..600).map(|_| next()).collect()
}
fn pair(a: &[u8], b: &[u8]) -> [Vec<u8>; 4] {
    [a.to_vec(), rc(a), b.to_vec(), rc(b)]
}
#[test]
fn pairs_with_a_mate_too_short_to_place_are_left_out() {
    let contigs = vec![sequence(713), sequence(918)];
    let mut seqs = Vec::new();
    seqs.extend(pair(&contigs[0][10..70], &rc(&contigs[0][150..210])));
    for i in 0..30 {
        seqs.extend(pair(
            &contigs[1][i..i + 20],
            &rc(&contigs[1][200 + i..220 + i]),
        ));
    }
    let reads = Reads {
        seqs,
        index: Default::default(),
        seed_counts: Default::default(),
        max_read_len: 60,
        overlength_rejections: Default::default(),
        overhang_cache: Default::default(),
    };
    assert_eq!(masks(&contigs, &reads, &[true, true], None), vec![1]);
    assert_eq!(relaxed_masks(&contigs, &reads, &[true, true]), vec![(1, 1)]);
    assert_eq!(cost_rows(&contigs, &reads, &[true, true]).len(), 1);
}
