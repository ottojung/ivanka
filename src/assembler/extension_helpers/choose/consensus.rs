use super::base::BASES;
use super::range::{count, edge, exhausted};
use super::Fork;

/// Report the strongest second allele once per extension. A minority is
/// credible only with independent coverage and a non-negligible fraction;
/// isolated sequencing errors must not create a branch.
pub(crate) fn choose_extension_forked(
    overhangs: &[impl AsRef<[u8]>],
    min_cov: usize,
    min_ratio: usize,
    max_extension: usize,
    thin: bool,
) -> (Vec<u8>, Option<Fork>) {
    let mut out = Vec::new();
    let mut fork = None;
    // Sort once, then track the single range sharing the chosen prefix.
    // Each step narrows that range by binary search instead of rescanning
    // every surviving suffix, which is the same count with less work.
    let mut suffixes = overhangs.iter().map(AsRef::as_ref).collect::<Vec<_>>();
    suffixes.sort_unstable();
    let (mut lo, mut hi) = (0, suffixes.len());
    let mut counts = [0usize; 4];
    count(&suffixes, lo, hi, 0, &mut counts);
    for i in 0..max_extension {
        let mut sorted = counts;
        sorted.sort_unstable_by(|a, b| b.cmp(a));
        let Some(last) = super::thin::column(&counts, &sorted, min_cov, min_ratio, thin) else {
            break;
        };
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
        if last {
            break;
        }
        lo = exhausted(&suffixes, lo, hi, i);
        let low = edge(&suffixes, lo, hi, i, base, false);
        hi = edge(&suffixes, low, hi, i, base, true);
        lo = low;
        let mut next = [0usize; 4];
        count(&suffixes, lo, hi, i + 1, &mut next);
        counts = next;
    }
    (out, fork)
}
