use super::{coverage, pair, K};
use std::cmp::Reverse;

// Greedy priority keeps the longest, best-supported protected extension first,
// so a shorter path is judged against stronger evidence, never the reverse.
pub(super) fn run(
    candidates: &mut Vec<(usize, (Vec<u8>, usize))>,
    protected: usize,
    reads: Option<&[Vec<u8>]>,
) {
    let protected = protected.min(candidates.len());
    let Some(reads) = reads else { return };
    if protected < 2 || reads.is_empty() {
        return;
    }
    let mut order: Vec<usize> = (0..protected).collect();
    order.sort_by_key(|&i| {
        (
            Reverse(candidates[i].1 .0.len()),
            Reverse(candidates[i].1 .1),
            i,
        )
    });
    let mut keep = vec![true; candidates.len()];
    let mut retained: Vec<Vec<u8>> = Vec::new();
    let mut supports: Vec<usize> = Vec::new();
    for i in order {
        let (seq, support) = &candidates[i].1;
        let redundant = seq.len() >= K
            && supports.iter().any(|&s| s >= *support)
            && coverage::covered(seq, &retained)
            && pair::explained(seq, &retained, reads);
        if redundant {
            keep[i] = false;
            eprintln!(
                "IVANKA_SEED_CONSOLIDATED len={} support={support} retained={}",
                seq.len(),
                retained.len()
            );
            continue;
        }
        retained.push(seq.clone());
        supports.push(*support);
    }
    let mut at = 0usize;
    candidates.retain(|_| {
        let yes = keep[at];
        at += 1;
        yes
    });
}
