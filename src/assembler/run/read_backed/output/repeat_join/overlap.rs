//! Best suffix-of-`x` / prefix-of-`y` terminal overlap by net score.
pub(super) const MIN_OVERLAP: usize = 256;
pub(super) const MAX_OVERLAP: usize = 1500;
/// Minimum matches minus mismatches over the overlap window.
pub(super) const MIN_NET: i64 = 60;
/// Maximum net score still treated as a repeat artifact. A stronger
/// terminal overlap indicates the two contigs genuinely share sequence,
/// so truncating one would discard alignable bases.
pub(super) const MAX_NET: i64 = 150;
/// Minimum exact-base identity over the overlap window (percent).
/// Diverged repeat copies can sit near 55%; unrelated terminal
/// sequence sits near 25% at these lengths.
pub(super) const MIN_IDENTITY_PCT: usize = 50;

/// Returns (net score, overlap length, matches) for the best overlap
/// meeting the length, net-score and identity floors.
pub(super) fn best_overlap(x: &[u8], y: &[u8]) -> Option<(i64, usize, usize)> {
    let max = MAX_OVERLAP.min(x.len()).min(y.len());
    if max < MIN_OVERLAP {
        return None;
    }
    let mut best: Option<(i64, usize, usize)> = None;
    for len in MIN_OVERLAP..=max {
        let xs = &x[x.len() - len..];
        let ys = &y[..len];
        let matches = xs.iter().zip(ys.iter()).filter(|(a, b)| a == b).count();
        let net = 2 * matches as i64 - len as i64;
        if net < MIN_NET || matches * 100 < MIN_IDENTITY_PCT * len {
            continue;
        }
        if best.is_none_or(|(b_net, _, _)| net > b_net) {
            best = Some((net, len, matches));
        }
    }
    best
}
