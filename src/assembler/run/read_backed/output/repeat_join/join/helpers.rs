//! Deterministic sequences shared by the join tests.

use super::join_collinear;
use super::rc;

/// Reproducible pseudo-random DNA.
pub(super) fn random(seed: u64, len: usize) -> Vec<u8> {
    let mut state = seed.wrapping_mul(6364136223846793005).wrapping_add(1);
    (0..len)
        .map(|_| {
            state = state
                .wrapping_mul(6364136223846793005)
                .wrapping_add(1442695040888963407);
            b"ACGT"[((state >> 33) & 3) as usize]
        })
        .collect()
}

/// Change an irregular 1-in-`step` share of the bases.
pub(super) fn mutate(seq: &[u8], step: usize) -> Vec<u8> {
    seq.iter()
        .enumerate()
        .map(|(i, &base)| {
            if (i.wrapping_mul(2654435761)) % step != 0 {
                return base;
            }
            match base {
                b'A' => b'C',
                b'C' => b'G',
                b'G' => b'T',
                _ => b'A',
            }
        })
        .collect()
}

pub(super) fn entry(seq: Vec<u8>) -> (String, Vec<u8>) {
    (format!(">t len={}", seq.len()), seq)
}

pub(super) fn cat(parts: &[&[u8]]) -> Vec<u8> {
    parts.concat()
}

/// Two collinear pieces of a 4000-base haplotype overlapping by 1000.
pub(super) fn pieces(truth: &[u8]) -> (Vec<u8>, Vec<u8>) {
    (truth[..2500].to_vec(), truth[1500..].to_vec())
}

/// Entries for one join attempt: left piece, the given right piece, a witness.
pub(super) fn joined(truth: &[u8], second: Vec<u8>) -> Vec<(String, Vec<u8>)> {
    let witness = mutate(truth, 40);
    let (x, _) = pieces(truth);
    let mut entries = vec![entry(x), entry(second), entry(witness)];
    join_collinear(&mut entries, 16);
    entries
}

pub(super) fn reversed(seq: &[u8]) -> Vec<u8> {
    rc(seq)
}
