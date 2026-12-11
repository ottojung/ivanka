//! Phase-split sibling lineage. A group id is shared only by the exact
//! pieces of one armed split, so a later selection can keep a complementary
//! piece instead of losing a whole generating truth.

/// Remap the lineage of `originals` onto the current `kept` contigs.
/// Survivors keep their group; a sequence with no unused original match
/// (a refill, rescue or replacement) gets a fresh group of its own.
pub(super) fn remap(originals: &[Vec<u8>], kept: &[Vec<u8>], parents: &[usize]) -> Vec<usize> {
    let mut used = vec![false; originals.len()];
    let mut fresh = parents.iter().max().map_or(0, |m| m + 1);
    kept.iter()
        .map(|seq| {
            let found = originals
                .iter()
                .enumerate()
                .position(|(i, original)| !used[i] && original == seq);
            match found {
                Some(index) => {
                    used[index] = true;
                    parents[index]
                }
                None => {
                    let id = fresh;
                    fresh += 1;
                    id
                }
            }
        })
        .collect()
}

/// Give every appended contig its own lineage group.
pub(super) fn extend(parents: &mut Vec<usize>, added: usize) {
    let start = parents.iter().max().map_or(0, |m| m + 1);
    parents.extend((0..added).map(|k| start + k));
}

/// Merge a later split's parent indices with the existing lineage.
pub(super) fn compose(base: &[usize], split: &[usize]) -> Vec<usize> {
    let mut counts = vec![0usize; base.len()];
    for &parent in split {
        counts[parent] += 1;
    }
    let mut fresh = base.iter().max().map_or(0, |m| m + 1);
    let mut assigned = vec![None; base.len()];
    split
        .iter()
        .map(|&parent| match assigned[parent] {
            Some(id) => id,
            None if counts[parent] > 1 => {
                let id = fresh;
                fresh += 1;
                assigned[parent] = Some(id);
                id
            }
            None => base[parent],
        })
        .collect()
}
