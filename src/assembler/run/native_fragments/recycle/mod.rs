use super::{additive, extension, rc, represent, rolling_canonical_kmers, support, Reads};
use std::collections::HashSet;

mod choose;
pub(super) mod refill;
#[cfg(test)]
mod tests;
#[cfg(test)]
use super::tests::{reads, sequence};

/// Preserve the E result. Reuse capacity only if one verified, intact
/// observation contains two nonprotected slots in the same orientation.
/// MAS uses the same anchor eligibility as extension; default keeps record
/// counting. `apply` extends only from the gated list.
pub(super) fn verified(
    contigs: &mut Vec<Vec<u8>>,
    represented: &mut HashSet<u64>,
    candidates: &[(Vec<u8>, usize)],
    protected: usize,
    limit: usize,
    reads: &Reads,
    mas: bool,
) {
    let joins = |s: &[u8]| choose::slots(contigs, s, protected).len() >= 2;
    if candidates.iter().any(|(s, _)| joins(s) || joins(&rc(s))) {
        let eligible = extension::evidence::eligible_recycle(contigs, candidates, reads, mas);
        apply(contigs, represented, &eligible, protected, limit, reads);
    }
}

fn apply(
    contigs: &mut Vec<Vec<u8>>,
    represented: &mut HashSet<u64>,
    candidates: &[(Vec<u8>, usize)],
    protected: usize,
    limit: usize,
    reads: &Reads,
) {
    let mut removed = 0;
    // Phase state is recomputed after every merge mutation: each accepted
    // replacement changes the contigs later candidates are judged against.
    while let Some(choice) = {
        let phased = extension::phase::retain(contigs, candidates, reads);
        choose::best(contigs, represented, &phased, protected)
    } {
        represent::cover(represented, &choice.seq);
        contigs[choice.slots[0]] = choice.seq;
        for &slot in choice.slots[1..].iter().rev() {
            contigs.remove(slot);
            removed += 1;
        }
    }
    if removed > 0 {
        // Fill refreshes the filter before each of its own additions.
        let refilled = additive::fill(contigs, represented, candidates, limit, reads);
        // Extension receives only candidates still phase-clean after the
        // fill mutations above, never the raw list.
        let phased = extension::phase::retain(contigs, candidates, reads);
        extension::extend(&mut contigs[protected..], represented, &phased);
        eprintln!("IVANKA_NATIVE_FRAGMENT_RECYCLED removed={removed} refilled={refilled}");
    }
}
