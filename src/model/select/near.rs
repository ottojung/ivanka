//! Whether two contigs are near-copies, by the pairs one of them owns.
use super::Table;

/// Best log-probability of pair `entries` on contig `c`.
pub(super) fn on(entries: &[(usize, f64, usize, usize)], c: usize) -> f64 {
    let lps = entries.iter().filter(|e| e.0 == c).map(|e| e.1);
    lps.fold(f64::NEG_INFINITY, f64::max)
}

/// Whether contig `c` explains nine in ten pairs owned by slot `other`
/// (contig `oc`) within one nat: near-copies, not different strains.
pub(super) fn near_copy(
    table: &Table,
    owner: &[Option<usize>],
    c: usize,
    other: usize,
    oc: usize,
) -> bool {
    let mine = table
        .iter()
        .enumerate()
        .filter(|(p, _)| owner[*p] == Some(other));
    let close: Vec<bool> = mine
        .map(|(_, (e, _))| on(e, c) >= on(e, oc) - 1.0)
        .collect();
    let near = close.iter().filter(|&&x| x).count();
    !close.is_empty() && near as f64 >= 0.9 * close.len() as f64
}
