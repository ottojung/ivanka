use super::extension::preferred;
use super::order;
use std::collections::HashSet;

pub(super) fn span_favorites(
    candidates: &[(usize, (Vec<u8>, usize))],
    n: usize,
    protected: usize,
) -> HashSet<usize> {
    let mut spans = candidates
        .iter()
        .filter(|(i, (_, reads))| *i >= protected && *reads > 0)
        .map(|(i, (seq, reads))| (*i, (*reads as u128) * (seq.len() as u128)))
        .collect::<Vec<_>>();
    spans.sort_unstable_by(|a, b| b.1.cmp(&a.1).then_with(|| a.0.cmp(&b.0)));
    let ordinary = candidates.len() <= n.saturating_mul(2);
    let cap = if ordinary {
        (n.saturating_sub(protected) / 4).min(1)
    } else {
        (n / 2).min(8)
    };
    spans
        .into_iter()
        .filter(|(i, _)| !ordinary || preferred(candidates, *i))
        .take(cap)
        .map(|(i, _)| i)
        .collect()
}

pub(crate) fn ranked_candidates(
    seqs: Vec<Vec<u8>>,
    counts: Vec<usize>,
    n: usize,
    protected: usize,
) -> Vec<(usize, (Vec<u8>, usize))> {
    assert_eq!(seqs.len(), counts.len());
    let mut candidates = seqs.into_iter().zip(counts).enumerate().collect::<Vec<_>>();
    let favorites = span_favorites(&candidates, n, protected);
    candidates.sort_unstable_by(|a, b| order::compare(a, b, &favorites, protected));
    candidates
}
