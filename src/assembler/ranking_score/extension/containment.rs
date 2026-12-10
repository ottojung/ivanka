use super::rolling_canonical_kmers;
use std::collections::{HashMap, HashSet};

/// Whether `long` is a near-identical terminal extension of `short`.
///
/// The shorter path's canonical k-mers must map collinearly onto one end of the
/// longer path, and the two paths must be near-identical in both directions:
/// a path that is mostly new sequence is a chimera or a distinct haplotype, not
/// a terminal extension. Internal containment is not an extension either.
pub(super) fn terminal_extension(short: &[u8], long: &[u8]) -> bool {
    let short_kmers = rolling_canonical_kmers(short).collect::<Vec<_>>();
    let long_kmers = rolling_canonical_kmers(long).collect::<Vec<_>>();
    if short_kmers.is_empty() || long_kmers.len() <= short_kmers.len() {
        return false;
    }
    let mut positions: HashMap<u64, Vec<usize>> = HashMap::new();
    for (index, kmer) in long_kmers.iter().enumerate() {
        positions.entry(*kmer).or_default().push(index);
    }
    let mut offsets: HashMap<isize, usize> = HashMap::new();
    for (index, kmer) in short_kmers.iter().enumerate() {
        if let Some(matches) = positions.get(kmer) {
            for &position in matches {
                *offsets
                    .entry(position as isize - index as isize)
                    .or_default() += 1;
            }
        }
    }
    let Some((&offset, &shared)) = offsets.iter().max_by_key(|(_, count)| **count) else {
        return false;
    };
    if shared * 20 < short_kmers.len() * 19 || shared * 20 < long_kmers.len() * 19 || offset < 0 {
        return false;
    }
    let offset = offset as usize;
    let slack = 5.max(short_kmers.len() / 100);
    (offset <= slack || offset + short_kmers.len() + slack >= long_kmers.len())
        && super::contiguity::end_adjacent(&short_kmers, &positions, offset, long_kmers.len())
}

/// Mutual component identity: both paths are >=90% represented in the other.
/// The 90% radius matches the alignment floor and keeps a better-supported
/// alternative that a stricter redundancy cutoff would hide.
pub(super) fn near_identical(a: &[u8], b: &[u8]) -> bool {
    let a_kmers = rolling_canonical_kmers(a).collect::<HashSet<_>>();
    let b_kmers = rolling_canonical_kmers(b).collect::<HashSet<_>>();
    if a_kmers.is_empty() || b_kmers.is_empty() {
        return false;
    }
    let shared = a_kmers.iter().filter(|kmer| b_kmers.contains(kmer)).count();
    shared * 10 >= a_kmers.len() * 9 && shared * 10 >= b_kmers.len() * 9
}
