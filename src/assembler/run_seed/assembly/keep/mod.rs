#[cfg(test)]
mod tests;
mod walked;

pub(crate) use walked::Walked;

use super::rolling_canonical_kmers;
use super::HashSet;

/// True when an exact copy of `seq` is already present in any contig.
pub(super) fn contained(contigs: &[Vec<u8>], seq: &[u8]) -> bool {
    contigs
        .iter()
        .any(|c| c.len() >= seq.len() && c.windows(seq.len()).any(|w| w == seq))
}

/// True when `seed` already lies inside an accepted contig. Growing it again
/// mostly re-walks represented sequence; the extension is deterministic, so
/// the result is contained unless a fork separates the two walks.
pub(super) fn represented(contigs: &[Vec<u8>], seed: u64) -> bool {
    contigs
        .iter()
        .any(|c| rolling_canonical_kmers(c).any(|k| k == seed))
}

/// True when a revisit output has a length a genuine haplotype can have
/// relative to the accepted contig it was deferred from: full-length
/// (>=95%) like a second haplotype hidden in a mosaic, or clearly shorter
/// (<90%) like a distinct element. Between them the product is the owner
/// with a divergent tail - a truncated re-walk - which is neither.
pub(super) fn distinct_length(owner: usize, revisited: usize) -> bool {
    revisited * 100 < owner * 90 || revisited * 100 >= owner * 95
}

/// Pick the longest alternative that is clearly distinct from the primary
/// contig. A fork that merely re-derives the majority is not a haplotype.
pub(super) fn alternative(
    candidates: &[(Vec<u8>, usize)],
    primary: &[u8],
) -> Option<(Vec<u8>, usize)> {
    let known = rolling_canonical_kmers(primary).collect::<HashSet<_>>();
    candidates
        .iter()
        .filter(|(seq, _)| seq.len() >= 500)
        .filter(|(seq, _)| {
            let kmers = rolling_canonical_kmers(seq).collect::<Vec<_>>();
            let shared = kmers.iter().filter(|k| known.contains(k)).count();
            // At most 10% shared still admits a diverged haplotype: the two
            // generating truths here share about 5.6% of their 31-mers.
            shared * 10 <= kmers.len()
        })
        .max_by_key(|(seq, _)| seq.len())
        .cloned()
}
