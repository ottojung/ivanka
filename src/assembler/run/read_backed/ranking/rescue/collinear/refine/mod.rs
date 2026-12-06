use super::{anchors, cost_rows, rolling_canonical_kmers, support, CostRow, Reads};
mod candidates;
mod select;

pub(in super::super) fn choose(
    seqs: &[Vec<u8>],
    reads: &Reads,
    eligible: &[bool],
    masks: &[u16],
    chosen: (usize, usize),
) -> (usize, usize) {
    let (span, _) = anchors::describe(&seqs[chosen.0], &seqs[chosen.1]);
    if span >= 7500 {
        return chosen;
    }
    let alternatives = candidates::alternatives(seqs, eligible, masks, chosen, span);
    if alternatives.is_empty() {
        return chosen;
    }
    let mut needed = vec![false; seqs.len()];
    needed[0] = true;
    needed[chosen.0] = true;
    needed[chosen.1] = true;
    for &(a, b, _) in &alternatives {
        needed[a] = true;
        needed[b] = true;
    }
    let rows = cost_rows(seqs, reads, &needed);
    let result = select::choose(seqs, &alternatives, &rows, chosen).unwrap_or(chosen);
    if result != chosen {
        eprintln!(
            "IVANKA_COLLINEAR_REFINE components={},{}",
            result.0, result.1
        );
    }
    result
}
