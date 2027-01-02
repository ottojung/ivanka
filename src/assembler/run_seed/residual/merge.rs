pub(super) use super::order::MIN_NOVEL_KMERS;
use super::order::{cover, rank_fresh, redundant, MAX_FRESH};
use super::{rolling_canonical_kmers, Reads};
use std::collections::HashSet;

/// Append fresh contigs that add novel sequence, never replacing existing
/// ones. Canonical 31-mers make the novelty test orientation-independent.
///
/// A fresh contig is redundant when one existing contig already covers it.
/// Union coverage alone is not redundancy: a mosaic family can contain every
/// k-mer of a genuine haplotype while no single path represents it. At most
/// one such path is appended per round, best supported first, so the residual
/// pass cannot inflate the pool that final read-backed selection ranks.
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
    let covers: Vec<HashSet<u64>> = contigs.iter().map(|c| cover(c)).collect();
    let mut added = 0;
    for (seq, count) in rank_fresh(fresh, fresh_support) {
        let keys = cover(&seq);
        let explained = redundant(&keys, &covers);
        #[cfg(feature = "haplotype-owner-experiment")]
        let novel_kmers = known
            .iter()
            .all(|c| keys.difference(c).count() >= MIN_NOVEL_KMERS);
        #[cfg(not(feature = "haplotype-owner-experiment"))]
        let novel_kmers = keys.difference(&known).count() >= MIN_NOVEL_KMERS;
        if added == MAX_FRESH
            || (!novel_kmers && explained)
            || super::mosaic::reject(reads, contigs, &seq)
        {
            continue;
        }
        #[cfg(feature = "haplotype-owner-experiment")]
        known.push(keys);
        #[cfg(not(feature = "haplotype-owner-experiment"))]
        known.extend(keys);
        contigs.push(seq);
        support.push(count);
        added += 1;
    }
    added
}
