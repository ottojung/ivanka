use super::{identity, overlap, rolling_canonical_kmers, Reads};
use std::collections::{HashMap, HashSet};

/// The pair's joined fragment when it is an accepted candidate: both mates
/// must be consistent with one exact full-fragment reconstruction.
fn joined(a: &[u8], b: &[u8], wanted: &HashSet<Vec<u8>>) -> Option<Vec<u8>> {
    for (left, right) in [(a, b), (b, a)] {
        if let Some(seq) = overlap::unique(left, right) {
            if wanted.contains(&seq) {
                return Some(seq);
            }
        }
    }
    None
}

/// One vote per distinct extending-mate locus. A pair votes only when its
/// joined fragment is an accepted candidate and the extending mate has a
/// unique maximal match in the contig; PCR copies then collapse to one
/// locus while independent fragments at distinct loci stay separate.
pub(super) fn collect(
    reads: &Reads,
    contigs: &[Vec<u8>],
    wanted: &HashSet<Vec<u8>>,
    counts: &mut HashMap<u64, usize>,
) -> (usize, HashSet<Vec<u8>>) {
    let mut anchors = HashSet::new();
    let mut witnessed = HashSet::new();
    let mut local = HashSet::new();
    for pair in reads.seqs.chunks_exact(4) {
        let Some(seq) = joined(&pair[0], &pair[2], wanted) else {
            continue;
        };
        let Some(anchor) = identity::extender(contigs, &seq, &pair[0], &pair[2]) else {
            continue;
        };
        if !anchors.insert(anchor) {
            continue;
        }
        local.clear();
        for read in [&pair[0], &pair[2]] {
            local.extend(rolling_canonical_kmers(read).filter(|k| counts.contains_key(k)));
        }
        for k in &local {
            *counts.get_mut(k).expect("requested key") += 1;
        }
        witnessed.insert(seq);
    }
    (anchors.len(), witnessed)
}
