use super::kmers;
use std::collections::HashSet;

/// Whether `candidate` keeps a distinguishing allele against every partner
/// that is mutually distinguishable in the original input.
///
/// `current[j]` is the emitted sequence for an earlier entry and the original
/// sequence for a later one: a later trim only removes k-mers, which can
/// never make a subset relation newly true, so this check is order-safe.
pub(super) fn preserves_allele(
    index: usize,
    original: &[HashSet<u64>],
    current: &[HashSet<u64>],
    candidate: &[u8],
) -> bool {
    let candidate = kmers(candidate);
    let own = &original[index];
    original.iter().enumerate().all(|(other, partner)| {
        other == index
            || own.is_subset(partner)
            || partner.is_subset(own)
            || !candidate.is_subset(&current[other])
    })
}
