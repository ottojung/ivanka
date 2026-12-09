use super::overlap;
use std::collections::{HashMap, HashSet};

/// Default-off molecule-aware support: one vote per distinct anchor locus
/// and a minimum anchor floor on every extension k-mer.
#[derive(Clone, Copy, Debug)]
pub(in super::super) struct Mas {
    pub(in super::super) min_anchors: usize,
}

impl Default for Mas {
    fn default() -> Self {
        Self { min_anchors: 3 }
    }
}

/// Keep anchored candidates whose extension beyond a contained contig is
/// covered by at least `min` distinct anchors. The contig prefix is already
/// supported and is not re-scored.
pub(super) fn anchored(
    contigs: &[Vec<u8>],
    candidates: &[(Vec<u8>, usize)],
    witnessed: &HashSet<Vec<u8>>,
    counts: &HashMap<u64, usize>,
    min: usize,
) -> Vec<(Vec<u8>, usize)> {
    let mut eligible = candidates
        .iter()
        .filter_map(|(seq, _)| {
            if !witnessed.contains(&overlap::canonical(seq)) {
                return None;
            }
            let floor = floor(contigs, seq, counts)?;
            (floor >= min).then(|| (seq.clone(), floor))
        })
        .collect::<Vec<_>>();
    super::rank::order(&mut eligible);
    eligible
}

/// Weakest anchor count on windows crossing either boundary of the
/// largest contained contig.
fn floor(contigs: &[Vec<u8>], seq: &[u8], counts: &HashMap<u64, usize>) -> Option<usize> {
    let (at, len) = contigs
        .iter()
        .filter_map(|old| super::identity::offset(seq, old).map(|at| (at, old.len())))
        .max_by_key(|&(_, len)| len)?;
    let right = at.saturating_add(len).saturating_sub(30);
    let mut floor = usize::MAX;
    for part in [&seq[..(at + 30).min(seq.len())], &seq[right..]] {
        for k in super::rolling_canonical_kmers(part) {
            floor = floor.min(counts.get(&k).copied().unwrap_or(0));
        }
    }
    (floor != usize::MAX).then_some(floor)
}
