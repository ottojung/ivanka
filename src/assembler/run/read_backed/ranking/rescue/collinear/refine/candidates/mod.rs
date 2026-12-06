use super::{anchors, rolling_canonical_kmers, support};
use std::collections::BTreeMap;
mod structure;

pub(super) type Candidate = (usize, usize, support::Fit);

pub(super) fn alternatives(
    seqs: &[Vec<u8>],
    eligible: &[bool],
    masks: &[u16],
    chosen: (usize, usize),
    span: usize,
) -> Vec<Candidate> {
    let total = masks.len();
    let placed = masks.iter().filter(|&&m| m != 0).count();
    let baseline = masks.iter().filter(|&&m| m & 1 != 0).count();
    let mut hist = BTreeMap::new();
    for &m in masks {
        *hist.entry(m).or_insert(0usize) += 1;
    }
    let hist: Vec<_> = hist.into_iter().collect();
    let original = support::fit(&hist, chosen.0, chosen.1);
    let mut alternatives = Vec::new();
    for a in 0..seqs.len() {
        for b in a + 1..seqs.len() {
            let (x, y) = (seqs[a].len(), seqs[b].len());
            if (a, b) == chosen || !eligible[a] || !eligible[b] || x.min(y) * 5 < x.max(y) * 4 {
                continue;
            }
            let f = support::fit(&hist, a, b);
            if f.union * 100 < placed * 90
                || f.smaller * 100 < total * 10
                || f.union * 100 < original.union * 95
            {
                continue;
            }
            if !(support::novel(&f, total, baseline, a == 0)
                || (f.lost * 100 <= baseline * 5 && support::split(&seqs[0], &seqs[a], &seqs[b])))
            {
                continue;
            }
            alternatives.push((a, b, f));
        }
    }
    structure::retain(seqs, span, &mut alternatives);
    alternatives
}
