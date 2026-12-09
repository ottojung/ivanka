use super::{anchor, choose, eligible_for, mas, prepare, records, Reads};
use std::collections::{HashMap, HashSet};

/// Count raw pair evidence. Anchor mode requires a coherent joined witness
/// and dedups votes by extending-mate locus; the default counts one vote
/// per distinct pair identity and is unchanged.
pub(super) fn collect(
    reads: &Reads,
    contigs: Option<&[Vec<u8>]>,
    wanted: &HashSet<Vec<u8>>,
    counts: &mut HashMap<u64, usize>,
) -> (usize, HashSet<Vec<u8>>) {
    match contigs {
        Some(contigs) => anchor::collect(reads, contigs, wanted, counts),
        None => records::collect(reads, wanted, counts),
    }
}

/// Contig-aware entry used by the extension filter.
pub(in super::super) fn eligible(
    contigs: &[Vec<u8>],
    candidates: &[(Vec<u8>, usize)],
    reads: &Reads,
    mas: Option<mas::Mas>,
) -> Vec<(Vec<u8>, usize)> {
    let accept = |seq: &[u8]| {
        contigs
            .iter()
            .any(|old| choose::containing(old, seq).is_some())
    };
    let Some(mas) = mas else {
        return eligible_for(candidates, reads, accept);
    };
    let (wanted, mut counts) = prepare::collect(candidates, accept);
    if wanted.is_empty() {
        return Vec::new();
    }
    let (_, witnessed) = collect(reads, Some(contigs), &wanted, &mut counts);
    mas::anchored(contigs, candidates, &witnessed, &counts, mas.min_anchors)
}
