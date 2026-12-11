//! Search both orders and orientations for the best guarded pair.
use super::overlap::{best_overlap, MIN_OVERLAP};
use super::rc;
use super::shared::shared_refused;

/// (net score, first contig, second contig, overlap length, matches).
pub(super) type Candidate = (i64, Vec<u8>, Vec<u8>, usize, usize);

/// (net, x, y, overlap length, matches) for the best candidate pair.
pub(super) fn best_pair(seqs: [&Vec<u8>; 2]) -> Option<Candidate> {
    let mut best: Option<Candidate> = None;
    for (first, second) in [(0usize, 1usize), (1, 0)] {
        let xs = [seqs[first].clone(), rc(seqs[first])];
        let ys = [seqs[second].clone(), rc(seqs[second])];
        for x in &xs {
            for y in &ys {
                let Some((net, len, matches)) = best_overlap(x, y) else {
                    continue;
                };
                if x.len() < len + MIN_OVERLAP || y.len() < len + MIN_OVERLAP {
                    continue;
                }
                if shared_refused(x, y, len) {
                    continue;
                }
                if best.as_ref().is_none_or(|(b_net, _, _, _, _)| net > *b_net) {
                    best = Some((net, x.clone(), y.clone(), len, matches));
                }
            }
        }
    }
    best
}
