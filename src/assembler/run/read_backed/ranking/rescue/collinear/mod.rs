//! A long path can combine divergent strains whose shared 31-mers are sparse.
//! Require distributed, collinear shorter paths and preserve original witnesses.
use super::{cost_rows, rc, rolling_canonical_kmers, support, CostRow, Reads};
mod anchors;
mod candidates;
mod limits;
mod refine;
mod select;
pub(super) use refine::choose as refine;

pub(super) fn choose(
    seqs: &[Vec<u8>],
    reads: &Reads,
    eligible: &[bool],
    masks: &[u16],
) -> Option<(usize, usize)> {
    let candidates = candidates::pairs(seqs, eligible, masks);
    if candidates.is_empty() {
        return None;
    }
    let mut needed = vec![false; seqs.len()];
    needed[0] = true;
    for &(a, b, _) in &candidates {
        needed[a] = true;
        needed[b] = true;
    }
    let rows = cost_rows(seqs, reads, &needed);
    let choice = select::choose(seqs, &candidates, &rows)?;
    eprintln!(
        "IVANKA_COLLINEAR_SPLIT components={},{}",
        choice.0, choice.1
    );
    Some(choice)
}
