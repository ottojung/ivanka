mod choose;
pub(super) mod evidence;
#[cfg(test)]
mod mas_tests;
pub(super) mod phase;
#[cfg(feature = "residual-fragment-emission")]
mod residual;
use super::{rc, represent, rolling_canonical_kmers, FastMap, Reads};
#[cfg(feature = "residual-fragment-emission")]
pub(crate) use residual::residual;
use std::collections::HashSet;

/// Check an unambiguous original-pair/direct-read witness and local support
/// before extending. The existing selection rank is not altered; anchor
/// support is an explicit default-off experiment.
pub(super) fn verified(
    contigs: &mut [Vec<u8>],
    represented: &mut HashSet<u64>,
    candidates: &[(Vec<u8>, usize)],
    reads: &Reads,
    mas: bool,
) {
    let mas = mas.then(evidence::Mas::default);
    let eligible = evidence::eligible(contigs, candidates, reads, mas);
    let phased = phase::retain(contigs, &eligible, reads);
    extend(contigs, represented, &phased);
}

/// Caller excludes protected seeds; every replaced sequence stays intact.
/// Every accepted extension strictly enlarges the represented key set.
pub(super) fn extend(
    contigs: &mut [Vec<u8>],
    represented: &mut HashSet<u64>,
    candidates: &[(Vec<u8>, usize)],
) {
    while let Some(choice) = choose::best(contigs, represented, candidates) {
        eprintln!(
            "IVANKA_NATIVE_FRAGMENT_EXTENDED old_len={} new_len={} distinct_new_kmers={}",
            contigs[choice.0].len(),
            choice.1.len(),
            choice.2
        );
        represent::cover(represented, &choice.1);
        contigs[choice.0] = choice.1;
    }
}
