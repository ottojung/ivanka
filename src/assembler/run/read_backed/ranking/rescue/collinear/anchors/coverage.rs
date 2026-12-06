use super::K;

// Distributed collinearity, not just a short identical terminal segment.
pub(super) fn distributed(points: &[(usize, usize)], la: usize, lb: usize) -> bool {
    let (Some(&(x0, y0)), Some(&(x1, y1))) = (points.first(), points.last()) else {
        return false;
    };
    if (x1 - x0 + K) * 10 < la * 9 || (y1 - y0 + K) * 10 < lb * 9 {
        return false;
    }
    let mut a = [0usize; 10];
    let mut b = [0usize; 10];
    for &(x, y) in points {
        a[x * 10 / la] += 1;
        b[y * 10 / lb] += 1;
    }
    a.iter().filter(|&&n| n >= 3).count() >= 9 && b.iter().filter(|&&n| n >= 3).count() >= 9
}
