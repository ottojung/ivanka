use super::{rolling_canonical_kmers, Reads, K};
use std::collections::HashSet;

/// A residual contig must contribute at least this many 31-mers absent from
/// every existing contig. Two hundred bases of novel sequence separates a
/// real extension or haplotype from duplicate noise.
pub(super) const MIN_NOVEL_KMERS: usize = 200;

/// Append fresh contigs that add novel sequence, never replacing existing
/// ones. Canonical 31-mers make the novelty test orientation-independent.
///
/// `support` counts distinct reads from the read set that produced each
/// contig. Counts on appended residual contigs are therefore in residual-read
/// units; they stay in the private working copy and are never returned to
/// count-based selection (see `driver` and the parent module).
pub(super) fn novel(
    reads: &Reads,
    contigs: &mut Vec<Vec<u8>>,
    support: &mut Vec<usize>,
    fresh: Vec<Vec<u8>>,
    fresh_support: Vec<usize>,
) -> usize {
    #[cfg(feature = "haplotype-owner-experiment")]
    let mut known: Vec<HashSet<u64>> = contigs
        .iter()
        .map(|c| rolling_canonical_kmers(c).collect())
        .collect();
    #[cfg(not(feature = "haplotype-owner-experiment"))]
    let mut known: HashSet<u64> = contigs
        .iter()
        .flat_map(|c| rolling_canonical_kmers(c))
        .collect();
    let mut added = 0;
    for (seq, count) in fresh.into_iter().zip(fresh_support) {
        if seq.len() < K || count == 0 {
            continue;
        }
        let keys: HashSet<u64> = rolling_canonical_kmers(&seq).collect();
        #[cfg(feature = "haplotype-owner-experiment")]
        let novel_kmers = known
            .iter()
            .all(|c| keys.difference(c).count() >= MIN_NOVEL_KMERS);
        #[cfg(not(feature = "haplotype-owner-experiment"))]
        let novel_kmers = keys.difference(&known).count() >= MIN_NOVEL_KMERS;
        if novel_kmers && !super::mosaic::reject(reads, contigs, &seq) {
            #[cfg(feature = "haplotype-owner-experiment")]
            known.push(keys);
            #[cfg(not(feature = "haplotype-owner-experiment"))]
            known.extend(keys);
            contigs.push(seq);
            support.push(count);
            added += 1;
        }
    }
    added
}
