//! Strand-insensitive sequence near-identity for choosing among variants of
//! one reconstructed haplotype. Canonical 21-mers make a reverse-complemented
//! copy identical to its forward representation.
use std::collections::HashSet;

const KMER: usize = 21;

pub(super) fn near(left: &[u8], right: &[u8]) -> bool {
    let (a, b) = (kmers(left), kmers(right));
    if a.is_empty() || b.is_empty() {
        return false;
    }
    let shared = a.intersection(&b).count();
    // Dice >= 0.8 without floating point: 2*shared/(|a|+|b|) >= 4/5.
    2 * shared * 5 >= (a.len() + b.len()) * 4
}

fn kmers(sequence: &[u8]) -> HashSet<u64> {
    sequence.windows(KMER).filter_map(canonical).collect()
}

fn canonical(window: &[u8]) -> Option<u64> {
    let forward = encode(window)?;
    let reverse = window
        .iter()
        .rev()
        .try_fold(0u64, |acc, &base| Some((acc << 2) | complement(base)?))?;
    Some(forward.min(reverse))
}

fn encode(window: &[u8]) -> Option<u64> {
    window
        .iter()
        .try_fold(0u64, |acc, &base| Some((acc << 2) | code(base)?))
}

fn code(base: u8) -> Option<u64> {
    match base {
        b'A' => Some(0),
        b'C' => Some(1),
        b'G' => Some(2),
        b'T' => Some(3),
        _ => None,
    }
}

fn complement(base: u8) -> Option<u64> {
    match base {
        b'A' => Some(3),
        b'C' => Some(2),
        b'G' => Some(1),
        b'T' => Some(0),
        _ => None,
    }
}
