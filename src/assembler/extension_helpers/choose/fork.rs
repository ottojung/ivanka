use super::Fork;

/// Strongest credible second allele: it needs independent coverage and a
/// non-negligible fraction, so isolated sequencing errors cannot fork.
pub(super) fn detect(counts: [usize; 4], rank: usize, at: usize, min_cov: usize) -> Option<Fork> {
    let mut sorted = counts;
    sorted.sort_unstable_by(|a, b| b.cmp(a));
    if sorted[1] < min_cov.max(6) || sorted[1] * 10 < sorted[0] + sorted[1] {
        return None;
    }
    let alt = (0..4).find(|&j| j != rank && counts[j] == sorted[1])?;
    Some(Fork {
        at,
        base: [b'A', b'C', b'G', b'T'][alt],
        support: sorted[1],
    })
}
