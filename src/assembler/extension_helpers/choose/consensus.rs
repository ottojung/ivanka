use super::base::{code, BASES};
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
    let mut out = Vec::new();
    let mut fork = None;
    let mut remaining = overhangs.iter().map(AsRef::as_ref).collect::<Vec<_>>();
    let mut counts = [0usize; 4];
    remaining
        .iter()
        .filter_map(|s| s.first().and_then(|&b| code(b)))
        .for_each(|j| counts[j] += 1);
    for i in 0..max_extension {
        let mut sorted = counts;
        sorted.sort_unstable_by(|a, b| b.cmp(a));
        if sorted[0] < min_cov || sorted[0] < min_ratio.saturating_mul(sorted[1]) {
            break;
        }
        let rank = counts.iter().position(|n| *n == sorted[0]).unwrap();
        let base = BASES[rank];
        if fork.is_none() && sorted[1] >= min_cov.max(6) && sorted[1] * 10 >= sorted[0] + sorted[1]
        {
            let alt = (0..4)
                .find(|&j| j != rank && counts[j] == sorted[1])
                .unwrap();
            fork = Some(Fork {
                at: i,
                base: BASES[alt],
                support: sorted[1],
            });
        }
        out.push(base);
        // Keep the suffixes that agree here and count the next base among them,
        // in one pass: the same counts a separate pass would find.
        let mut next = [0usize; 4];
        remaining.retain(|suffix| {
            let keep = suffix.get(i) == Some(&base);
            if let Some(j) = suffix.get(i + 1).and_then(|&b| code(b)).filter(|_| keep) {
                next[j] += 1;
            }
            keep
        });
        counts = next;
    }
    (out, fork)
}
