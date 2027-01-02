use super::{Index, Reads, K};
use std::collections::HashMap;

/// Independent exact whole-pair support for a bounded augmented path pool.
pub(in super::super::super::super) fn wide_masks(
    contigs: &[&[u8]],
    reads: &Reads,
    eligible: &[bool],
) -> Vec<u64> {
    assert!(contigs.len() <= 64);
    let indexes: Vec<_> = contigs
        .iter()
        .zip(eligible)
        .map(|(s, &yes)| yes.then(|| Index::new(s)))
        .collect();
    let mut distinct = HashMap::new();
    for pair in reads.seqs.as_chunks::<4>().0.iter().take(80_000) {
        // Same population as masks(): a mate shorter than one k-mer is never placed.
        if pair[0].len() < K || pair[2].len() < K {
            continue;
        }
        let a = pair[0].as_slice().min(pair[1].as_slice());
        let b = pair[2].as_slice().min(pair[3].as_slice());
        let mut mask = 0u64;
        for (i, index) in indexes.iter().enumerate() {
            if index.as_ref().is_some_and(|idx| idx.paired(pair)) {
                mask |= 1 << i;
            }
        }
        *distinct.entry((a.min(b), a.max(b))).or_insert(0u64) |= mask;
    }
    distinct.into_values().collect()
}

#[cfg(test)]
mod tests;
