use super::{Index, Reads, K};
use std::collections::HashMap;

pub(in super::super::super::super) fn relaxed_masks(
    contigs: &[Vec<u8>],
    reads: &Reads,
    eligible: &[bool],
) -> Vec<(u16, u16)> {
    let indexes: Vec<_> = contigs
        .iter()
        .zip(eligible)
        .map(|(s, &yes)| yes.then(|| Index::new(s)))
        .collect();
    let mut distinct = HashMap::<_, (u16, u16)>::new();
    for pair in reads.seqs.as_chunks::<4>().0.iter().take(80_000) {
        // Same population as masks(): a mate shorter than one k-mer can never
        // be placed, so the pair would only dilute the shares read from here.
        if pair[0].len() < K || pair[2].len() < K {
            continue;
        }
        let a = pair[0].as_slice().min(pair[1].as_slice());
        let b = pair[2].as_slice().min(pair[3].as_slice());
        let identity = (a.min(b), a.max(b));
        let (mut unique, mut relaxed) = (0u16, 0u16);
        for (i, index) in indexes.iter().enumerate() {
            if let Some(idx) = index {
                if idx.paired(pair) {
                    unique |= 1 << i;
                    relaxed |= 1 << i;
                } else if idx.any_paired(pair) {
                    relaxed |= 1 << i;
                }
            }
        }
        let v = distinct.entry(identity).or_default();
        v.0 |= unique;
        v.1 |= relaxed;
    }
    distinct.into_values().collect()
}
