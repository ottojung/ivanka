//! Shared helpers for the pair-distinctness ceiling tests.

use super::*;
use std::collections::HashSet;

mod boundary;
mod near;
mod repeats;
mod selection;

fn path(seed: u64, len: usize) -> Vec<u8> {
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

fn rc(seq: &[u8]) -> Vec<u8> {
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

fn kmers(seq: &[u8]) -> HashSet<u64> {
    rolling_canonical_kmers(seq).collect()
}

fn sampled(seq: &[u8]) -> std::collections::HashMap<u64, u32> {
    rolling_canonical_kmers(seq).map(|k| (k, 10)).collect()
}

/// First 1020 nt of `a` plus a novel 180 nt tail: mutual 31-mer containment
/// is around 85%, inside the historical 95% ceiling but above 75%.
fn near_identical(a: &[u8], seed: u64) -> Vec<u8> {
    [&a[..1020], path(seed, 180).as_slice()].concat()
}

fn mutual_percent(a: &HashSet<u64>, b: &HashSet<u64>) -> usize {
    let common = a.intersection(b).count();
    common * 100 / a.len().max(b.len()).max(1)
}
