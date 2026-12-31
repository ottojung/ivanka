use std::collections::HashMap;

/// Whether the dominant-offset mapping reaches the end of `short` adjacent to
/// the proposed extension.
///
/// The length arithmetic in [`super::containment::terminal_extension`] is also
/// satisfied by an internal insertion: a path can gain bases in the middle and
/// still differ from the shorter one by exactly the dominant offset. Require
/// the anchors at that offset to touch the neighbouring end, so only a real
/// end extension is reserved.
pub(super) fn end_adjacent(
    short_kmers: &[u64],
    positions: &HashMap<u64, Vec<usize>>,
    offset: usize,
    long_kmers: usize,
) -> bool {
    let mut first = usize::MAX;
    let mut last = 0usize;
    for (index, kmer) in short_kmers.iter().enumerate() {
        if positions.get(kmer).is_some_and(|matches| {
            matches
                .iter()
                .any(|&position| position as isize - index as isize == offset as isize)
        }) {
            first = first.min(index);
            last = index;
        }
    }
    let edge = 5;
    first != usize::MAX
        && (offset == 0 || first <= edge)
        && (offset + short_kmers.len() >= long_kmers || short_kmers.len() - 1 - last <= edge)
}

#[cfg(test)]
mod bounds;
#[cfg(test)]
mod tests;
