use super::Fork;

/// Report the strongest second allele once per extension. A minority is
/// credible only with independent coverage and a non-negligible fraction;
/// isolated sequencing errors must not create a branch.
pub(crate) fn choose_extension_forked(
    overhangs: &[impl AsRef<[u8]>],
    min_cov: usize,
    min_ratio: usize,
    max_extension: usize,
) -> (Vec<u8>, Option<Fork>) {
    let bases = [b'A', b'C', b'G', b'T'];
    let mut out = Vec::new();
    let mut fork = None;
    let mut remaining = overhangs.iter().map(AsRef::as_ref).collect::<Vec<_>>();
    for i in 0..max_extension {
        let mut counts = [0usize; 4];
        for &suffix in &remaining {
            if let Some(j) = suffix
                .get(i)
                .and_then(|b| bases.iter().position(|x| x == b))
            {
                counts[j] += 1;
            }
        }
        let mut sorted = counts;
        sorted.sort_unstable_by(|a, b| b.cmp(a));
        if sorted[0] < min_cov || sorted[0] < min_ratio.saturating_mul(sorted[1]) {
            break;
        }
        let rank = counts.iter().position(|n| *n == sorted[0]).unwrap();
        let base = bases[rank];
        if fork.is_none() && sorted[1] >= min_cov.max(6) && sorted[1] * 10 >= sorted[0] + sorted[1]
        {
            let alt = (0..4)
                .find(|&j| j != rank && counts[j] == sorted[1])
                .unwrap();
            fork = Some(Fork {
                at: i,
                base: bases[alt],
                support: sorted[1],
            });
        }
        out.push(base);
        remaining.retain(|suffix| suffix.get(i) == Some(&base));
    }
    (out, fork)
}
