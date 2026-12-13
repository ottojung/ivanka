use super::Entry;

/// Canonical orientation: the lexicographically smaller of a sequence and
/// its reverse complement. Two entries in this form compare as genomes.
pub(super) fn canonical(seq: &[u8]) -> Vec<u8> {
    let reversed = super::rc(seq);
    if seq <= reversed.as_slice() {
        seq.to_vec()
    } else {
        reversed
    }
}

/// Exact substring test; an empty needle never matches.
pub(super) fn contains(haystack: &[u8], needle: &[u8]) -> bool {
    !needle.is_empty()
        && needle.len() <= haystack.len()
        && haystack
            .windows(needle.len())
            .any(|window| window == needle)
}

/// Polish order: longest first, so the dominant contig keeps the existing
/// behavior before any alternate is considered.
#[cfg(feature = "terminal-polish-secondary-experiment")]
pub(super) fn targets(entries: &[Entry]) -> Vec<usize> {
    let mut order: Vec<usize> = (0..entries.len()).collect();
    order.sort_by_key(|&i| (std::cmp::Reverse(entries[i].1.len()), i));
    order
}

#[cfg(not(feature = "terminal-polish-secondary-experiment"))]
pub(super) fn targets(entries: &[Entry]) -> Vec<usize> {
    entries
        .iter()
        .enumerate()
        .max_by_key(|(i, (_, sequence))| (sequence.len(), std::cmp::Reverse(*i)))
        .map(|(i, _)| vec![i])
        .unwrap_or_default()
}
