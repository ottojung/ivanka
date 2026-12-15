//! Deterministic reads for the fusion-profile tests.
use super::Reads;

pub(super) fn rc(seq: &[u8]) -> Vec<u8> {
    seq.iter()
        .rev()
        .map(|b| match b {
            b'A' => b'T',
            b'T' => b'A',
            b'C' => b'G',
            _ => b'C',
        })
        .collect()
}

pub(super) fn sequence(mut x: u64, length: usize) -> Vec<u8> {
    (0..length)
        .map(|_| {
            x ^= x << 13;
            x ^= x >> 7;
            x ^= x << 17;
            b"ACGT"[(x & 3) as usize]
        })
        .collect()
}

pub(super) fn pair(genome: &[u8], first: usize, second: usize) -> [Vec<u8>; 4] {
    let a = genome[first..first + 100].to_vec();
    let b = genome[second..second + 100].to_vec();
    [a.clone(), rc(&a), rc(&b), b]
}

pub(super) fn reads(pairs: Vec<[Vec<u8>; 4]>) -> Reads {
    Reads {
        seqs: pairs.into_iter().flatten().collect(),
        index: Default::default(),
        seed_counts: Default::default(),
        max_read_len: 100,
        overlength_rejections: Default::default(),
        overhang_cache: Default::default(),
        molecules: Vec::new(),
        molecule_umis: Vec::new(),
    }
}
