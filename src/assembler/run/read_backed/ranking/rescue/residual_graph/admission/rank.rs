use super::support;

/// Rank eligible seed sources by the admission key: higher novel support,
/// then higher union support, then lower index. The first entry is the
/// source single-attempt admission would choose; later entries are the
/// bounded retry order.
pub(super) fn ranked(
    seqs: &[Vec<u8>],
    eligible: &[bool],
    hist: &[(u16, usize)],
    placed: usize,
) -> Vec<usize> {
    // The seed source only pre-screens: the residual path itself must later
    // explain 90% of placed pairs, so the source may explain somewhat less.
    let mut scored: Vec<(usize, usize, usize)> = (1..seqs.len())
        .filter(|&i| {
            eligible[i]
                && seqs[i].len().min(seqs[0].len()) * 5 >= seqs[i].len().max(seqs[0].len()) * 4
        })
        .filter_map(|i| {
            let f = support::fit(hist, 0, i);
            (f.union * 100 >= placed * 85 && f.novel * 100 >= placed * 5)
                .then_some((f.novel, f.union, i))
        })
        .collect();
    scored.sort_unstable_by(|a, b| b.0.cmp(&a.0).then(b.1.cmp(&a.1)).then(a.2.cmp(&b.2)));
    scored.into_iter().map(|(_, _, i)| i).collect()
}
