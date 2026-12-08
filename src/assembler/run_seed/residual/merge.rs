use super::{rolling_canonical_kmers, Reads, K};
use std::collections::HashSet;

/// A residual contig must contribute at least this many 31-mers absent from
/// every existing contig. Two hundred bases of novel sequence separates a
/// real extension or haplotype from duplicate noise.
const MIN_NOVEL_KMERS: usize = 200;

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
        if keys.difference(&known).count() >= MIN_NOVEL_KMERS
            && !super::mosaic::reject(reads, contigs, &seq)
        {
            known.extend(keys);
            contigs.push(seq);
            support.push(count);
            added += 1;
        }
    }
    added
}
