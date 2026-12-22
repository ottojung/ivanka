/// Best within-read mismatch change point of one mapped mate, if the two
/// sides differ by at least 5 points and the dirtier side reaches 4%.
pub(super) fn change_point(seq: &[u8], read: &[u8], off: usize) -> Option<usize> {
    let n = read.len();
    if n < 40 {
        return None;
    }
    let target = &seq[off..off + n];
    let mismatched = |a: &u8, b: &u8| i64::from(a != b);
    let total = read
        .iter()
        .zip(target)
        .map(|(a, b)| mismatched(a, b))
        .sum::<i64>();
    // The left mismatch count is carried forward instead of storing a prefix
    // vector; the score numerator is |c*total - n*left|, exactly the
    // |right*c - left*(n-c)| it replaces.
    let mut left = read[..20]
        .iter()
        .zip(&target[..20])
        .map(|(a, b)| mismatched(a, b))
        .sum::<i64>();
    let mut best: Option<(i64, i64, usize, i64)> = None;
    for c in 20..=(n - 20) {
        if c > 20 {
            left += mismatched(&read[c - 1], &target[c - 1]);
        }
        let num = (c as i64 * total - n as i64 * left).abs();
        let den = (c * (n - c)) as i64;
        let better = best
            .is_none_or(|(bn, bd, _, _)| (num as i128 * bd as i128) > (bn as i128 * den as i128));
        if better {
            best = Some((num, den, c, left));
        }
    }
    let (num, den, c, left) = best?;
    let right = total - left;
    (num * 20 >= den && (left as u64 * 25 >= c as u64 || right as u64 * 25 >= (n - c) as u64))
        .then_some(off + c)
}
