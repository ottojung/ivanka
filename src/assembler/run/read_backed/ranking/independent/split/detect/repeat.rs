//! Refuse a split whose flanks repeat each other.
//! Two independently sampled genomes share few exact k-mers, while a
//! concatemer of one amplicon repeats the shorter flank inside the longer
//! one. Only the candidate's own sequence is compared.
use std::collections::HashSet;

const K: usize = 31;
// Fused distinct genomes measured at 9% and 15%; a concatemer at 98%.
const MAX_SHARED_PERCENT: usize = 50;

fn complement(base: &u8) -> u8 {
    match base {
        b'A' => b'T',
        b'C' => b'G',
        b'G' => b'C',
        b'T' => b'A',
        other => *other,
    }
}

fn kmers(sequence: &[u8]) -> HashSet<Vec<u8>> {
    let upper = sequence.to_ascii_uppercase();
    upper
        .windows(K)
        .map(|w| w.to_vec().min(w.iter().rev().map(complement).collect()))
        .collect()
}

pub(in super::super) fn repeated(left: &[u8], right: &[u8]) -> bool {
    let (short, long) = if left.len() <= right.len() {
        (left, right)
    } else {
        (right, left)
    };
    let short = kmers(short);
    let long = kmers(long);
    let shared = short.iter().filter(|k| long.contains(*k)).count();
    !short.is_empty() && shared * 100 >= short.len() * MAX_SHARED_PERCENT
}

#[cfg(test)]
#[path = "repeat_tests.rs"]
mod tests;
