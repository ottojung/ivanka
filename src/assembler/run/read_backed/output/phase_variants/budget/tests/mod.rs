//! Unit tests for the per-case attribution budget.

mod ranking;
mod spending;

use super::select::select;

/// A deterministic pseudo-random sequence, so k-mers do not repeat.
fn seq(seed: u64, len: usize) -> Vec<u8> {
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

fn entries(seqs: &[Vec<u8>]) -> Vec<(String, Vec<u8>)> {
    seqs.iter().map(|s| (">c".to_string(), s.clone())).collect()
}
