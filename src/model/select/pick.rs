//! Which of two near-copies the prune drops.
use super::near::{near_copy, on};
use super::Table;

/// The slot other than `at` that best explains most pairs `at` owns.
fn partner(table: &Table, set: &[usize], owner: &[Option<usize>], at: usize) -> Option<usize> {
    let mut votes = vec![0usize; set.len()];
    let mine = table
        .iter()
        .enumerate()
        .filter(|(p, _)| owner[*p] == Some(at));
    for (_, (entries, _)) in mine {
        let others = (0..set.len())
            .filter(|&s| s != at)
            .map(|s| (s, on(entries, set[s])));
        let best = others
            .filter(|x| x.1.is_finite())
            .max_by(|a, b| a.1.total_cmp(&b.1));
        best.into_iter().for_each(|(slot, _)| votes[slot] += 1);
    }
    let slot = (0..set.len()).max_by_key(|&s| votes[s])?;
    (votes[slot] > 0).then_some(slot)
}

/// Slot to drop: `at`, or its near-copy partner when dropping the partner
/// keeps more likelihood (the pairs that tell the two apart decide).
pub(super) fn drop_slot(table: &Table, set: &[usize], owner: &[Option<usize>], at: usize) -> usize {
    let Some(other) = partner(table, set, owner, at) else {
        return at;
    };
    if !near_copy(table, owner, set[at], other, set[other]) {
        return at;
    }
    let without = |slot: usize| {
        let rest: Vec<usize> = (0..set.len())
            .filter(|&s| s != slot)
            .map(|s| set[s])
            .collect();
        super::super::em::fit(table, &rest).0
    };
    if without(other) > without(at) {
        other
    } else {
        at
    }
}
