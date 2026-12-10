const KMER: usize = 21;
const FLOOR: f64 = 0.8;

pub(super) fn near(left: &[u64], right: &[u64]) -> bool {
    if left.is_empty() || right.is_empty() {
        return false;
    }
    let shared = left
        .iter()
        .filter(|&k| right.binary_search(k).is_ok())
        .count();
    2.0 * shared as f64 / (left.len() + right.len()) as f64 >= FLOOR
}

pub(super) fn canonical(seq: &[u8]) -> Vec<u64> {
    if seq.len() < KMER {
        return Vec::new();
    }
    let mut kmers = (0..=seq.len() - KMER)
        .map(|i| code(&seq[i..i + KMER]))
        .collect::<Vec<_>>();
    kmers.sort_unstable();
    kmers.dedup();
    kmers
}

fn code(kmer: &[u8]) -> u64 {
    let forward = kmer.iter().fold(0, |x, &b| (x << 2) | base(b));
    let reverse = kmer
        .iter()
        .rev()
        .fold(0, |x, &b| (x << 2) | base(complement(b)));
    forward.min(reverse)
}

fn base(b: u8) -> u64 {
    match b {
        b'A' => 0,
        b'C' => 1,
        b'G' => 2,
        _ => 3,
    }
}

fn complement(b: u8) -> u8 {
    match b {
        b'A' => b'T',
        b'C' => b'G',
        b'G' => b'C',
        _ => b'A',
    }
}
