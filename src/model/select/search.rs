use super::Shared;
use super::Table;
use std::collections::HashMap;

/// Greedy search: make the move (one or two toggles) that raises the score
/// most, stop when no move helps. Scores are cached by set, so a set met
/// again in a later round is not fitted twice.
pub(crate) fn choose(all: &[Vec<u8>], table: &Table, pairs: usize) -> (Vec<usize>, f64) {
    let shared = Shared::new(all);
    let mut cache: HashMap<Vec<usize>, f64> = HashMap::new();
    let mut value_of = |set: &[usize]| {
        let mut key = set.to_vec();
        key.sort_unstable();
        // Scored in sorted order, so a set reached along different moves
        // gets one value (the sums inside the fit follow the set's order).
        if let Some(&value) = cache.get(&key) {
            return value;
        }
        let value = super::scored(&shared, all, table, &key, pairs);
        cache.insert(key, value);
        value
    };
    let mut set: Vec<usize> = Vec::new();
    let mut current = value_of(&set);
    for _ in 0..4 * all.len() + 4 {
        let mut best: Option<(Vec<usize>, f64)> = None;
        let moves = (0..all.len()).flat_map(|c| (c..all.len()).map(move |d| (c, d)));
        let moves = moves.map(|(c, d)| step(&set, c, d));
        for next in moves {
            let value = value_of(&next);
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
