/// A deterministic pseudo-random sequence, so k-mers do not repeat.
pub(super) fn seq(seed: u64, len: usize) -> Vec<u8> {
    let mut state = seed.wrapping_mul(6364136223846793005).wrapping_add(1);
    (0..len)
        .map(|_| {
            state = state
                .wrapping_mul(6364136223846793005)
                .wrapping_add(1442695040888963407);
            b"ACGT"[(state >> 62) as usize]
        })
        .collect()
}

/// Copy of `base` with a substitution every `step` bases.
pub(super) fn mutate(base: &[u8], step: usize) -> Vec<u8> {
    let mut out = base.to_vec();
    out.iter_mut()
        .step_by(step)
        .for_each(|b| *b = if *b == b'A' { b'C' } else { b'A' });
    out
}

pub(super) fn entries(seqs: &[Vec<u8>]) -> Vec<(String, Vec<u8>)> {
    seqs.iter().map(|s| (">c".to_string(), s.clone())).collect()
}
