use super::place::Table;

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
    let (likelihood, owner) = super::em::fit(table, set);
    likelihood + super::gaps::gaps(all, table, set, &owner) - cost
}

/// Greedy search: add the candidate that raises the score most, drop any
/// contig whose removal raises it, stop when no move helps.
pub(crate) fn choose(all: &[Vec<u8>], table: &Table, pairs: usize) -> (Vec<usize>, f64) {
    let mut set: Vec<usize> = Vec::new();
    let mut current = score(all, table, &set, pairs);
    for _ in 0..4 * all.len() + 4 {
        let mut best: Option<(Vec<usize>, f64)> = None;
        let moves = (0..all.len()).map(|c| {
            let mut next = set.clone();
            match next.iter().position(|&s| s == c) {
                Some(at) => {
                    next.remove(at);
                }
                None => next.push(c),
            }
            next
        });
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
