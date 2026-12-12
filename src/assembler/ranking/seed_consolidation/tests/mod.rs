use super::select_supported_contigs_with_kmers;

mod junction;
mod negatives;

pub(super) fn path(seed: u64, len: usize) -> Vec<u8> {
    let mut x = seed;
    (0..len)
        .map(|_| {
            x ^= x << 13;
            x ^= x >> 7;
            x ^= x << 17;
            b"ACGT"[(x & 3) as usize]
        })
        .collect()
}

pub(super) fn run(
    seqs: Vec<Vec<u8>>,
    counts: Vec<usize>,
    protected: usize,
    reads: Option<&[Vec<u8>]>,
) -> Vec<Vec<u8>> {
    select_supported_contigs_with_kmers(seqs, counts, 16, protected, &Default::default(), reads).0
}

#[test]
fn fully_covered_protected_extension_is_consolidated() {
    let (a, b) = (path(0x51, 200), path(0x52, 200));
    let joined = [a.as_slice(), b.as_slice()].concat();
    let kept = run(
        vec![joined.clone(), a.clone(), b.clone()],
        vec![150, 100, 100],
        3,
        Some(&[]),
    );
    assert_eq!(kept, vec![joined]);
    assert!(kept[0].windows(a.len()).any(|w| w == a));
    assert!(kept[0].windows(b.len()).any(|w| w == b));
}
