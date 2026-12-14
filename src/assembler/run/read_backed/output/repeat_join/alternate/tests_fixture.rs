use super::{rc, Reads};
use std::collections::HashMap;

pub(super) fn dna(length: usize, mut state: u64) -> Vec<u8> {
    (0..length)
        .map(|_| {
            state = state
                .wrapping_mul(6364136223846793005)
                .wrapping_add(1442695040888963407);
            b"ACGT"[(state >> 33) as usize & 3]
        })
        .collect()
}

/// `[copy 200][middle 1000][copy 200][tail 200]` with a unique terminal
/// junction and a unique internal copy.
pub(super) fn contig() -> Vec<u8> {
    let prefix = dna(200, 1);
    let mut middle = dna(1000, 2);
    let mut tail = dna(200, 3);
    middle[0] = b'A';
    tail[0] = b'C';
    [prefix.clone(), middle, prefix, tail].concat()
}

pub(super) fn reads(windows: &[&[u8]]) -> Reads {
    let mut seqs = Vec::new();
    for window in windows {
        seqs.push(window.to_vec());
        seqs.push(rc(window));
    }
    Reads {
        max_read_len: seqs.iter().map(Vec::len).max().unwrap_or(0),
        seqs,
        index: Default::default(),
        seed_counts: HashMap::new(),
        overhang_cache: Default::default(),
        overlength_rejections: Default::default(),
    }
}

/// Reads at both internal-copy boundaries, optionally also at the terminal
/// junction where the leading copy ends.
pub(super) fn boundary_reads(sequence: &[u8], terminal: bool) -> Reads {
    let (length, offset) = super::detect::terminal_copy(sequence).unwrap();
    let mut windows = vec![
        &sequence[offset - 50..offset + 50],
        &sequence[offset + length - 50..offset + length + 50],
    ];
    if terminal {
        windows.push(&sequence[length - 50..length + 50]);
    }
    reads(&windows)
}
