use super::select_supported_contigs_with_kmers;

pub(super) use super::rolling_canonical_kmers;

mod cases;
mod negatives;
mod seeds;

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

pub(super) fn revcomp(seq: &[u8]) -> Vec<u8> {
    seq.iter()
        .rev()
        .map(|&b| match b {
            b'A' => b'T',
            b'C' => b'G',
            b'G' => b'C',
            b'T' => b'A',
            _ => b'N',
        })
        .collect()
}

pub(super) fn pair(read: &[u8]) -> Vec<Vec<u8>> {
    let reverse = revcomp(read);
    vec![read.to_vec(), reverse.clone(), read.to_vec(), reverse]
}

pub(super) fn run(
    seqs: Vec<Vec<u8>>,
    counts: Vec<usize>,
    protected: usize,
    reads: Option<&[Vec<u8>]>,
) -> Vec<Vec<u8>> {
    select_supported_contigs_with_kmers(seqs, counts, 16, protected, &Default::default(), reads).0
}
