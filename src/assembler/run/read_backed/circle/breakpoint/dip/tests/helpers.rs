use super::Reads;

/// Deterministic pseudo-random DNA.
pub(super) fn haplotype(seed: u64, length: usize) -> Vec<u8> {
    let mut state = seed.wrapping_mul(0x9e3779b97f4a7c15) | 1;
    (0..length)
        .map(|_| {
            state = state
                .wrapping_mul(6364136223846793005)
                .wrapping_add(1442695040888963407);
            b"ACGT"[((state >> 33) & 3) as usize]
        })
        .collect()
}

pub(super) fn rc(sequence: &[u8]) -> Vec<u8> {
    sequence
        .iter()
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

const READ: usize = 150;
const INSERT: usize = 200;

/// Paired reads sampled from `genome`; `wrap` samples fragments on a circle.
pub(super) fn reads(genome: &[u8], wrap: bool) -> Reads {
    let length = genome.len();
    let base = |position: usize| genome[position % length];
    let mut seqs = Vec::new();
    let starts = if wrap { length } else { length - INSERT + 1 };
    for start in 0..starts {
        let a: Vec<u8> = (0..READ).map(|i| base(start + i)).collect();
        let b: Vec<u8> = (0..READ).map(|i| base(start + INSERT - READ + i)).collect();
        let b = rc(&b);
        seqs.extend_from_slice(&[a.clone(), rc(&a), b.clone(), rc(&b)]);
    }
    Reads::from_indexed_seqs(seqs)
}
