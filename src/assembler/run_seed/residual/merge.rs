use super::{rolling_canonical_kmers, Reads, K};
use std::collections::HashSet;

/// A residual contig must contribute at least this many 31-mers absent from
/// every existing contig. Two hundred bases of novel sequence separates a
/// real extension or haplotype from duplicate noise.
const MIN_NOVEL_KMERS: usize = 200;

/// One contig covering this share of a candidate's 31-mers already represents
/// it. Below it, the family explains the candidate only by switching template.
const MAX_SINGLE_SHARE: usize = 95;

/// The residual pass adds a missing path, not a second candidate pool.
const MAX_FRESH: usize = 1;

fn cover(seq: &[u8]) -> HashSet<u64> {
    rolling_canonical_kmers(seq).collect()
}

/// True when one existing path already represents the candidate. Collective
/// coverage by several paths is not representation: it switches template.
pub(super) fn redundant(keys: &HashSet<u64>, covers: &[HashSet<u64>]) -> bool {
    let share = |other: &HashSet<u64>| keys.intersection(other).count() * 100 / keys.len().max(1);
    covers.iter().any(|c| share(c) >= MAX_SINGLE_SHARE)
}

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
    let mut known: HashSet<u64> = contigs
        .iter()
        .flat_map(|c| rolling_canonical_kmers(c))
        .collect();
    let covers: Vec<HashSet<u64>> = contigs.iter().map(|c| cover(c)).collect();
    let mut fresh: Vec<(usize, Vec<u8>, usize)> = fresh
        .into_iter()
        .zip(fresh_support)
        .enumerate()
        .filter(|(_, (seq, count))| seq.len() >= K && *count > 0)
        .map(|(i, (seq, count))| (i, seq, count))
        .collect();
    fresh.sort_by(|a, b| b.2.cmp(&a.2).then(a.0.cmp(&b.0)));
    let mut added = 0;
    for (_, seq, count) in fresh {
        let keys = cover(&seq);
        let explained = redundant(&keys, &covers);
        if added == MAX_FRESH
            || (keys.difference(&known).count() < MIN_NOVEL_KMERS && explained)
            || super::mosaic::reject(reads, contigs, &seq)
        {
            continue;
        }
        known.extend(keys);
        contigs.push(seq);
        support.push(count);
        added += 1;
    }
    added
}
