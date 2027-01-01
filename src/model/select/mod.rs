mod near;
mod pick;
mod prune;
#[cfg(test)]
pub(in crate::model) use prune::prune;
mod search;
mod shared;
mod wrap;
pub(crate) use wrap::unwrap;
#[cfg(test)]
mod tests;

#[cfg(test)]
use super::cost::description;
use super::cost::rc;
use super::place::Table;
use shared::Shared;

/// Smallest share of the explained pairs a contig may carry. A 10% floor
/// was tried on December 22, 2026 and lost more on 8% mixture components
/// than it saved in contigs, so it is off.
const FLOOR: f64 = 0.0;

/// The model's pick: the greedy search, then the prune, scored again.
pub(crate) fn choose(all: &[Vec<u8>], table: &Table, pairs: usize) -> (Vec<usize>, f64) {
    let (found, value) = search::climb(all, table, pairs);
    let mut set = prune::prune(table, found.clone());
    set.sort_unstable();
    let value = if set == found {
        value
    } else {
        score(all, table, &set, pairs)
    };
    (set, value)
}

/// Penalized score of `set`: fitted log-likelihood minus the cost of
/// describing its contigs, longest first, each given the ones before it.
pub(crate) fn score(all: &[Vec<u8>], table: &Table, set: &[usize], pairs: usize) -> f64 {
    scored(&Shared::new(all), all, table, set, pairs)
}

fn scored(shared: &Shared, all: &[Vec<u8>], table: &Table, set: &[usize], pairs: usize) -> f64 {
    let mut order = set.to_vec();
    order.sort_by_key(|&i| (std::cmp::Reverse(all[i].len()), i));
    let mut cost = 0.0;
    for (n, &i) in order.iter().enumerate() {
        cost += shared.description(i, &order[..n], pairs);
    }
    let (likelihood, owner, w) = super::em::fit(table, set);
    let explained = 1.0 - w[set.len()];
    if w[..set.len()].iter().any(|&x| x < FLOOR * explained) {
        return f64::NEG_INFINITY;
    }
    likelihood + super::gaps::gaps(all, table, set, &owner) - cost
}
