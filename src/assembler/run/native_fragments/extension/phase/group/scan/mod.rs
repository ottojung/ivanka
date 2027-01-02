mod best;
mod keep;
mod mate;

use super::build::Combined;
use super::votes::Votes;
use super::{rolling_canonical_kmers, Pair, Reads, MAX_GAP, MIN_ANCHOR};

/// Map every pair against one group, keeping per contig exactly the pairs
/// `pairs::mapped` would keep for it, in read order.
pub(super) fn mapped<'a>(
    combined: &Combined,
    seqs: &[&[u8]],
    reads: &'a Reads,
) -> Vec<Vec<Pair<'a>>> {
    let mut out: Vec<Vec<Pair<'a>>> = (0..seqs.len()).map(|_| Vec::new()).collect();
    let mut kmers: Vec<u64> = Vec::new();
    let mut votes = Votes::new(seqs, reads.max_read_len);
    let mut best: Vec<Option<best::Best>> = vec![None; seqs.len() * 2];
    for chunk in reads.seqs.chunks_exact(4) {
        votes.begin();
        best.fill(None);
        for m in 0..2 {
            mate::add(combined, &mut votes, &mut kmers, chunk, m);
        }
        best::absorb(&votes, seqs, chunk, &mut best);
        keep::pairs(chunk, &best, &mut out);
    }
    out
}
