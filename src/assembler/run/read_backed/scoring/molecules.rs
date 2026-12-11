use super::{matched, Hits, Reads, Statistics, K};
use std::collections::HashSet;

/// One molecule stands for one solid unit of evidence.
const SOLID: usize = 15;

/// Promote read-count statistics to molecule support in solid units without
/// reducing any read-count value. A molecule contributes at most one pair and
/// one depth observation per contig locus, so amplified copies of one original
/// fragment cannot look like independent coverage.
pub(super) fn promote(stats: &mut Statistics, contigs: &[Vec<u8>], reads: &Reads, hits: &Hits) {
    if reads.molecules.is_empty() {
        return;
    }
    let mut pairs = vec![0usize; contigs.len()];
    let mut depth = contigs
        .iter()
        .map(|seq| vec![0u32; seq.len().saturating_sub(K - 1)])
        .collect::<Vec<_>>();
    let (mut seen_pair, mut seen) = (HashSet::new(), HashSet::new());
    for (pair, oriented) in reads.seqs.chunks_exact(4).take(80_000).enumerate() {
        let Some(&molecule) = reads.molecules.get(pair) else {
            continue;
        };
        for (candidate, loci) in matched(hits, oriented) {
            if loci.len() < 2 {
                continue;
            }
            if seen_pair.insert((candidate, molecule)) {
                pairs[candidate] += 1;
            }
            for locus in loci {
                if seen.insert((candidate, locus, molecule)) {
                    depth[candidate][locus] += 1;
                }
            }
        }
    }
    for (candidate, molecule_pairs) in pairs.into_iter().enumerate() {
        stats.pairs[candidate] = stats.pairs[candidate].max(SOLID * molecule_pairs);
        for (read, molecule) in stats.depth[candidate].iter_mut().zip(&depth[candidate]) {
            *read = (*read).max((SOLID * *molecule as usize) as u32);
        }
    }
    stats.refresh_coverage();
}
