/// Coverage smoothing window; one fragment is roughly 200-500 bases.
const SMOOTH: usize = 101;
/// A dip must be at least this wide to be a fragment-coverage gap.
const MIN_DIP: usize = 100;
/// The dip must fall to this fraction of the interior median.
const DIP_RATIO: f64 = 0.5;

/// Bounds of the deepest smoothed dip away from the duplicated seam.
pub(super) fn profile(coverage: &[u32], margin: usize) -> Option<(usize, usize)> {
    let length = coverage.len();
    if length < 2 * margin + SMOOTH {
        return None;
    }
    let mut prefix = vec![0u64; 2 * length + 1];
    for position in 0..2 * length {
        prefix[position + 1] = prefix[position] + u64::from(coverage[position % length]);
    }
    let smooth =
        |position: usize| (prefix[position + SMOOTH] - prefix[position]) as f64 / SMOOTH as f64;
    let mut values: Vec<f64> = (margin..length - margin).map(smooth).collect();
    values.sort_by(f64::total_cmp);
    let median = values[values.len() / 2];
    if median <= 2.0 {
        return None;
    }
    let limit = DIP_RATIO * median;
    let (mut best, mut least) = (margin, f64::INFINITY);
    for position in margin..length - margin {
        let value = smooth(position);
        if value < least {
            least = value;
            best = position;
        }
    }
    if least > limit {
        return None;
    }
    let mut low = best;
    while low > margin && smooth(low - 1) <= limit {
        low -= 1;
    }
    let mut high = best;
    while high + 1 < length - margin && smooth(high + 1) <= limit {
        high += 1;
    }
    (high - low + 1 >= MIN_DIP).then_some((low, high))
}
