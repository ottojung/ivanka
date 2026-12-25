use super::place::Table;

/// Smallest share of the explained pairs a contig may carry. A 10% floor
/// was tried on December 22, 2026 and lost more on 8% mixture components
/// than it saved in contigs, so it is off.
const FLOOR: f64 = 0.0;

/// Penalized score of `set`: fitted log-likelihood minus the cost of
/// describing its contigs, longest first, each given the ones before it.
pub(crate) fn score(all: &[Vec<u8>], table: &Table, set: &[usize], pairs: usize) -> f64 {
    let mut order = set.to_vec();
    order.sort_by_key(|&i| (std::cmp::Reverse(all[i].len()), i));
    let mut known: Vec<&[u8]> = Vec::new();
    let mut cost = 0.0;
    for &i in &order {
        cost += super::cost::description(&all[i], &known, pairs);
        known.push(&all[i]);
    }
    let (likelihood, owner, w) = super::em::fit(table, set);
    let explained = 1.0 - w[set.len()];
    if w[..set.len()].iter().any(|&x| x < FLOOR * explained) {
        return f64::NEG_INFINITY;
    }
    likelihood + super::gaps::gaps(all, table, set, &owner) - cost
}

/// Greedy search: make the move (one or two toggles) that raises the score
/// most, stop when no move helps.
pub(crate) fn choose(all: &[Vec<u8>], table: &Table, pairs: usize) -> (Vec<usize>, f64) {
    let mut set: Vec<usize> = Vec::new();
    let mut current = score(all, table, &set, pairs);
    for _ in 0..4 * all.len() + 4 {
        let mut best: Option<(Vec<usize>, f64)> = None;
        let moves = (0..all.len()).flat_map(|c| (c..all.len()).map(move |d| (c, d)));
        let moves = moves.map(|(c, d)| step(&set, c, d));
        for next in moves {
            let value = score(all, table, &next, pairs);
            if value > current + 1e-9 && best.as_ref().is_none_or(|b| value > b.1) {
                best = Some((next, value));
            }
        }
        let Some((next, value)) = best else { break };
        set = next;
        current = value;
    }
    set.sort_unstable();
    (set, current)
}

/// The set with `c` and `d` toggled (only `c` when they are equal): single
/// additions and removals, and pair moves such as a swap, so a joined
/// contig can give way to its two parts in one move.
fn step(set: &[usize], c: usize, d: usize) -> Vec<usize> {
    let mut next = set.to_vec();
    for x in if c == d { vec![c] } else { vec![c, d] } {
        match next.iter().position(|&s| s == x) {
            Some(at) => drop(next.remove(at)),
            None => next.push(x),
        }
    }
    next
}
