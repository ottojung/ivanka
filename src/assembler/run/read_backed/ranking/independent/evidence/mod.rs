mod approximate;
mod relaxed;
#[cfg(test)]
mod tests;
mod wide;
use super::{placement::Index, Reads, K};
pub(in super::super::super) use approximate::{cost_rows, CostRow};
pub(in super::super::super) use relaxed::relaxed_masks;
use std::collections::HashMap;
pub(in super::super::super) use wide::wide_masks;

// Deduplicate by both canonical read sequences, regardless of mate order.
// OR valid observed placement masks so orientation duplicates vote only once.
// Only complete uniquely placed mates can set a candidate bit; pairs with a
// mate too short to place are left out.
pub(in super::super::super) fn masks(
    contigs: &[Vec<u8>],
    reads: &Reads,
    eligible: &[bool],
    primary: Option<(usize, &[u8])>,
) -> Vec<u16> {
    let indexes: Vec<_> = contigs
        .iter()
        .zip(eligible)
        .enumerate()
        .map(|(i, (s, &yes))| {
            yes.then(|| {
                Index::new(
                    primary
                        .filter(|(p, _)| *p == i)
                        .map_or(s.as_slice(), |(_, seq)| seq),
                )
            })
        })
        .collect();
    let mut distinct = HashMap::new();
    for pair in reads.seqs.as_chunks::<4>().0.iter().take(80_000) {
        // A mate shorter than one k-mer can never be placed, so such a pair
        // would only dilute the pair-share floors that read these masks.
        if pair[0].len() < K || pair[2].len() < K {
            continue;
        }
        let a = pair[0].as_slice().min(pair[1].as_slice());
        let b = pair[2].as_slice().min(pair[3].as_slice());
        let identity = (a.min(b), a.max(b));
        let mut mask = 0u16;
        for (i, index) in indexes.iter().enumerate() {
            if index.as_ref().is_some_and(|idx| idx.paired(pair)) {
                mask |= 1 << i;
            }
        }
        *distinct.entry(identity).or_insert(0u16) |= mask;
    }
    distinct.into_values().collect()
}
