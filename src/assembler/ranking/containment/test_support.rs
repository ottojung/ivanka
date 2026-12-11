use super::replace;

pub(super) fn random(len: usize) -> Vec<u8> {
    let mut x = 0x9e3779b97f4a7c15u64;
    (0..len)
        .map(|_| {
            x ^= x << 13;
            x ^= x >> 7;
            x ^= x << 17;
            b"ACGT"[(x & 3) as usize]
        })
        .collect()
}

pub(super) fn reverse_complement(seq: &[u8]) -> Vec<u8> {
    seq.iter()
        .rev()
        .map(|&base| match base {
            b'A' => b'T',
            b'C' => b'G',
            b'G' => b'C',
            b'T' => b'A',
            other => other,
        })
        .collect()
}

pub(super) fn attempt(
    short: Vec<u8>,
    long: Vec<u8>,
    short_support: usize,
    long_support: usize,
) -> bool {
    let mut retained = vec![short];
    let mut supports = vec![short_support];
    replace(&long, long_support, &mut retained, &mut supports)
}
