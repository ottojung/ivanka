use super::K;

// Distributed collinearity, not just a short identical terminal segment.
pub(super) fn measure(points: &[(usize, usize)], la: usize, lb: usize) -> (usize, usize) {
    let (Some(&(x0, y0)), Some(&(x1, y1))) = (points.first(), points.last()) else {
        return (0, 0);
    };
    let span = ((x1 - x0 + K) * 10000 / la).min((y1 - y0 + K) * 10000 / lb);
    let mut a = [0usize; 10];
    let mut b = [0usize; 10];
    for &(x, y) in points {
        a[x * 10 / la] += 1;
        b[y * 10 / lb] += 1;
    }
    (
        span,
        a.iter()
            .filter(|&&n| n >= 3)
            .count()
            .min(b.iter().filter(|&&n| n >= 3).count()),
    )
}
#[cfg(test)]
pub(super) fn distributed(points: &[(usize, usize)], la: usize, lb: usize) -> bool {
    let (span, windows) = measure(points, la, lb);
    span >= 9000 && windows >= 9
}
