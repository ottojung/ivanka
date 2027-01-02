use super::{Index, Reads, K};
use std::collections::HashMap;

pub(in super::super::super::super) type CostRow = ([u8; 16], bool);

/// Minimum substitution distance for either orientation, deduplicating pairs.
/// A cost of five means no complete pair within the bounded substitution model.
pub(in super::super::super::super) fn cost_rows(
    contigs: &[Vec<u8>],
    reads: &Reads,
    eligible: &[bool],
) -> Vec<CostRow> {
    let indexes: Vec<_> = contigs
        .iter()
        .zip(eligible)
        .map(|(s, &yes)| yes.then(|| Index::new(s)))
        .collect();
    let mut distinct = HashMap::new();
    for pair in reads.seqs.as_chunks::<4>().0.iter().take(80_000) {
        // Same population as masks(): a mate shorter than one k-mer can never
        // be placed, so the pair would only dilute the shares read from here.
        if pair[0].len() < K || pair[2].len() < K {
            continue;
        }
        let a = pair[0].as_slice().min(pair[1].as_slice());
        let b = pair[2].as_slice().min(pair[3].as_slice());
        let v = distinct
            .entry((a.min(b), a.max(b)))
            .or_insert(([5u8; 16], false));
        for (i, index) in indexes.iter().enumerate() {
            if let Some(idx) = index {
                v.0[i] = v.0[i].min(idx.approximate_pair(pair));
                if i == 0 {
                    v.1 |= idx.paired(pair);
                }
            }
        }
    }
    distinct.into_values().collect()
}
