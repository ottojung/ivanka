mod identity;
mod terminal;

#[cfg(test)]
mod support_tests;
#[cfg(test)]
mod test_support;
#[cfg(test)]
mod tests;

use super::rolling_canonical_kmers;
use std::collections::HashSet;
use terminal::terminal_match;

/// The shorter path must explain at least nine tenths of the longer support.
const SUPPORT_PRIOR: usize = 9;
const SUPPORT_TOTAL: usize = 10;

/// A retained path that `seq` extends at one terminus with near-identical
/// sequence.
///
/// Such a path is a k-mer shadow of the extension, not a competing haplotype.
/// Replacing it keeps supported terminal sequence without passing both
/// near-identical contigs downstream. The extension must be read-supported:
/// the longer path needs at least the shorter path's support, and the shorter
/// path must explain nearly all of the longer path's support. A mosaic gains
/// support from several haplotypes, so it does not replace one of its
/// components. Both orientations count because assembled paths are unoriented.
/// Internal containment is not a terminal extension, so it keeps the ordinary
/// haplotype-diversity rule.
pub(super) fn replace(
    seq: &[u8],
    support: usize,
    retained: &mut [Vec<u8>],
    retained_support: &mut [usize],
) -> bool {
    let reverse = super::rc(seq);
    let slot = retained
        .iter()
        .zip(retained_support.iter())
        .position(|(prior, &prior_support)| {
            !prior.is_empty()
                && prior.len() < seq.len()
                && support >= prior_support
                && prior_support * SUPPORT_TOTAL >= support * SUPPORT_PRIOR
                && terminal_match(seq, &reverse, prior)
        });
    let Some(slot) = slot else { return false };
    if shadowed_elsewhere(seq, slot, retained) {
        return false;
    }
    retained[slot] = seq.to_vec();
    retained_support[slot] = support;
    true
}

/// A candidate already covered by another retained path adds no unique
/// sequence; replacing one of its shadows would only perturb haplotype choice.
fn shadowed_elsewhere(seq: &[u8], slot: usize, retained: &[Vec<u8>]) -> bool {
    let keys: HashSet<u64> = rolling_canonical_kmers(seq).collect();
    retained.iter().enumerate().any(|(i, prior)| {
        i != slot && {
            let prior: HashSet<u64> = rolling_canonical_kmers(prior).collect();
            let shared = keys.iter().filter(|k| prior.contains(k)).count();
            shared * 20 >= keys.len() * 19
        }
    })
}
