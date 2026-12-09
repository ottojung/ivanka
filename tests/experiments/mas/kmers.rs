use super::seq::index;
use std::collections::HashSet;

pub(crate) const K: usize = 31;

pub(crate) fn kmers(seq: &[u8]) -> HashSet<u64> {
    let mut set = HashSet::new();
    let mut key = 0u64;
    let mut valid = 0usize;
    for &base in seq {
        match index(base) {
            Some(k) => {
                key = ((key << 2) | k as u64) & ((1u64 << (2 * K)) - 1);
                valid += 1;
                if valid >= K {
                    set.insert(key);
                }
            }
            None => {
                key = 0;
                valid = 0;
            }
        }
    }
    set
}

pub(crate) fn last_kmer(tail: &[u8], next: u8) -> Option<u64> {
    if tail.len() < K - 1 {
        return None;
    }
    let mut key = 0u64;
    for &base in tail[tail.len() - (K - 1)..]
        .iter()
        .chain(std::iter::once(&next))
    {
        key = (key << 2) | index(base)? as u64;
    }
    Some(key)
}
