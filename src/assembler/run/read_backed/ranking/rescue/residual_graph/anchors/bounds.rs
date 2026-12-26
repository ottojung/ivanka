pub(super) fn interval(
    path: &[(usize, usize)],
    p: usize,
    extent: usize,
    q: usize,
) -> Option<(usize, usize)> {
    let (&(x, y), &(a, b)) = (path.first()?, path.last()?);
    if (b - y + 15) * 100 < p * 85 || (a - x + 15) * 100 < p * 80 {
        return None;
    }
    let mut bins = [false; 10];
    for &(_, j) in path {
        bins[j * 10 / p] = true;
    }
    if bins.iter().filter(|&&v| v).count() < 9 {
        return None;
    }
    let lo = x.saturating_sub(y);
    let hi = q.min(a + extent.max(p) - b);
    let len = hi.checked_sub(lo)?;
    (len * 5 >= p * 4 && len * 4 <= extent.max(p) * 5).then_some((lo, hi))
}
