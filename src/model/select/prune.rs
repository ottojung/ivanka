//! After the search: drop contigs that own too few pairs (step 3).
use super::Table;

/// Smallest share of the pairs a set owns (posterior over one half) that
/// each contig must own. The greedy search keeps near-copies that each own
/// a sliver of the reads; at 10% the prune also dropped real 8% strains of
/// four-strain mixtures, at 5% only one of 464 synthetic cases loses.
pub(super) const OWN: f64 = 0.05;

/// Pairs owned by each slot of `set`.
pub(super) fn owned(owner: &[Option<usize>], slots: usize) -> Vec<usize> {
    let mut counts = vec![0usize; slots];
    owner.iter().flatten().for_each(|&s| counts[s] += 1);
    counts
}

/// Drop, one at a time, the slot owning the fewest pairs while it owns
/// less than `OWN` of the owned pairs; near-copies decide which one goes.
pub(in crate::model) fn prune(table: &Table, mut set: Vec<usize>) -> Vec<usize> {
    while set.len() > 1 {
        let (_, owner, _) = super::super::em::fit(table, &set);
        let counts = owned(&owner, set.len());
        let total: usize = counts.iter().sum();
        let least = (0..set.len()).min_by_key(|&s| counts[s]).unwrap_or(0);
        if counts[least] as f64 >= OWN * total as f64 {
            break;
        }
        set.remove(super::pick::drop_slot(table, &set, &owner, least));
    }
    set
}
