use super::support;
use std::cmp::Reverse;

/// Rank seed sources by the historical admission key. The first entry is
/// exactly the old single choice, so one-attempt callers keep its behavior.
pub(super) fn alts(
    hist: &[(u16, usize)],
    seqs: &[Vec<u8>],
    eligible: &[bool],
    placed: usize,
) -> Vec<usize> {
    let mut ranked: Vec<_> = (1..seqs.len())
        .filter(|&i| {
            eligible[i]
                && seqs[i].len().min(seqs[0].len()) * 5 >= seqs[i].len().max(seqs[0].len()) * 4
        })
        .filter_map(|i| {
            let f = support::fit(hist, 0, i);
            (f.union * 100 >= placed * 85 && f.novel * 100 >= placed * 5)
                .then_some(((f.novel, f.union, Reverse(i)), i))
        })
        .collect();
    ranked.sort_unstable_by(|a, b| b.0.cmp(&a.0));
    ranked.into_iter().map(|(_, i)| i).collect()
}

#[cfg(test)]
mod tests {
    use super::alts;

    #[test]
    fn first_is_the_historical_max_and_ties_prefer_the_smallest_index() {
        let seqs = vec![vec![b'A'; 1000], vec![b'C'; 1000], vec![b'G'; 1000]];
        let hist = [(1u16, 60usize), (2, 8), (4, 8)];
        assert_eq!(alts(&hist, &seqs, &[true; 3], 76), vec![1, 2]);
        assert_eq!(alts(&hist, &seqs, &[true, false, true], 76), vec![2]);
    }
}
