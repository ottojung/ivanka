use super::rc;

/// Deterministic pseudo-random DNA; distinct seeds give unrelated sequence.
pub(super) fn haplotype(seed: u64, len: usize) -> Vec<u8> {
    let mut state = seed.wrapping_mul(0x9e3779b97f4a7c15) | 1;
    (0..len)
        .map(|_| {
            state = state
                .wrapping_mul(6364136223846793005)
                .wrapping_add(1442695040888963407);
            b"ACGT"[((state >> 33) & 3) as usize]
        })
        .collect()
}

/// Flip `count` evenly spaced bases of `seq` to another base.
pub(super) fn errors(seq: &[u8], count: usize) -> Vec<u8> {
    let mut out = seq.to_vec();
    let step = out.len() / count;
    for i in 0..count {
        out[i * step] = match out[i * step] {
            b'A' => b'C',
            b'C' => b'G',
            b'G' => b'T',
            _ => b'A',
        };
    }
    out
}

/// One original pair in the loader's [a, rc(a), b, rc(b)] layout.
pub(super) fn pair(a: &[u8], b: &[u8]) -> Vec<Vec<u8>> {
    vec![a.to_vec(), rc(a), b.to_vec(), rc(b)]
}

pub(super) fn reads(pairs: Vec<Vec<Vec<u8>>>) -> super::Reads {
    super::Reads::from_indexed_seqs(pairs.into_iter().flatten().collect())
}
