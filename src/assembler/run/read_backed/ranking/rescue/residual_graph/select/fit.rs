use super::{support, Fit};
pub(super) fn fit(hist: &[(u64, usize)], a: usize, b: usize) -> Fit {
    let (x, y) = (1u64 << a, 1u64 << b);
    let mut f = Fit::default();
    let (mut ax, mut by) = (0, 0);
    for &(m, n) in hist {
        let sub = m & (x | y);
        f.union += usize::from(sub != 0) * n;
        ax += usize::from(sub == x) * n;
        by += usize::from(sub == y) * n;
        f.novel += usize::from(sub != 0 && m & 1 == 0) * n;
        f.lost += usize::from(sub == 0 && m & 1 != 0) * n;
    }
    f.smaller = ax.min(by);
    f
}

pub(super) fn accepted(
    f: &Fit,
    placed: usize,
    total: usize,
    baseline: usize,
    retain: bool,
) -> bool {
    // The two strains a rescue rebuilds need not explain minority strains:
    // in a 65/25/8/2 mixture they carry at most 90% of the pairs.
    f.union * 100 >= placed * 85
        && f.smaller * 100 >= total * 10
        && support::novel(f, total, baseline, retain)
}
