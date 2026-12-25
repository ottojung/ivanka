use super::{wide_masks, Reads};
fn sequence(mut x: u64) -> Vec<u8> {
    (0..600)
        .map(|_| {
            x ^= x << 13;
            x ^= x >> 7;
            x ^= x << 17;
            b"ACGT"[(x & 3) as usize]
        })
        .collect()
}
fn rc(s: &[u8]) -> Vec<u8> {
    s.iter()
        .rev()
        .map(|b| match b {
            b'A' => b'T',
            b'T' => b'A',
            b'C' => b'G',
            _ => b'C',
        })
        .collect()
}
#[test]
fn high_candidate_bits_and_mate_deduplication() {
    let contigs: Vec<_> = (0..20).map(|i| sequence(713 + i * 371)).collect();
    let mut seqs = Vec::new();
    for i in [0, 17] {
        let a = contigs[i][10..70].to_vec();
        let b = rc(&contigs[i][150..210]);
        for _ in 0..2 {
            seqs.extend([a.clone(), rc(&a), b.clone(), rc(&b)]);
            seqs.extend([b.clone(), rc(&b), a.clone(), rc(&a)]);
        }
    }
    let (long, short) = (contigs[3][10..70].to_vec(), rc(&contigs[3][150..170]));
    seqs.extend([long.clone(), rc(&long), short.clone(), rc(&short)]);
    let reads = Reads {
        seqs,
        index: Default::default(),
        seed_counts: Default::default(),
        max_read_len: 60,
        overlength_rejections: Default::default(),
        overhang_cache: Default::default(),
    };
    let seqs: Vec<_> = contigs.iter().map(Vec::as_slice).collect();
    let mut masks = wide_masks(&seqs, &reads, &[true; 20]);
    masks.sort_unstable();
    assert_eq!(masks, vec![1, 1 << 17]);
}
