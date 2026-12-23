//! Exact k-mer seed encoding and lookup.

use super::K;
use std::collections::HashMap;

pub(super) fn encode(seq: &[u8]) -> Option<u64> {
    let mut code = 0u64;
    for &base in seq {
        let digit = match base {
            b'A' => 0,
            b'C' => 1,
            b'G' => 2,
            b'T' => 3,
            _ => return None,
        };
        code = (code << 2) | digit;
    }
    Some(code)
}

/// First position of every exact K-mer.
pub(super) fn positions(seq: &[u8]) -> HashMap<u64, usize> {
    let mut out = HashMap::new();
    for at in 0..=seq.len().saturating_sub(K) {
        if let Some(key) = encode(&seq[at..at + K]) {
            out.entry(key).or_insert(at);
        }
    }
    out
}
