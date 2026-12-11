//! Original-pair spans on one candidate sequence.
use super::{Index, Reads};

// Match the mask builder's bound so detection sees the same pair evidence.
const LIMIT: usize = 80_000;

pub(super) fn spans(sequence: &[u8], reads: &Reads) -> Vec<(usize, usize)> {
    let index = Index::new(sequence);
    reads
        .seqs
        .as_chunks::<4>()
        .0
        .iter()
        .take(LIMIT)
        .filter_map(|pair| {
            index
                .inward_span(&pair[0], &pair[3])
                .or_else(|| index.inward_span(&pair[2], &pair[1]))
        })
        .collect()
}

/// Use the median length of the sampled original mates, not a fixed platform width.
pub(super) fn read_width(reads: &Reads) -> usize {
    let mut lengths: Vec<_> = reads
        .seqs
        .as_chunks::<4>()
        .0
        .iter()
        .take(LIMIT)
        .flat_map(|pair| [pair[0].len(), pair[2].len()])
        .collect();
    if lengths.is_empty() {
        return 0;
    }
    let mid = lengths.len() / 2;
    *lengths.select_nth_unstable(mid).1
}
