/// Best within-read mismatch change point of one mapped mate, if the two
/// sides differ by at least 5 points and the dirtier side reaches 4%.
pub(super) fn change_point(seq: &[u8], read: &[u8], off: usize) -> Option<usize> {
    let n = read.len();
    if n < 40 {
        return None;
    }
    let mut pref = vec![0u32; n + 1];
    for (i, base) in read.iter().enumerate() {
        pref[i + 1] = pref[i] + u32::from(*base != seq[off + i]);
    }
    let total = pref[n] as i64;
    let mut best: Option<(i64, i64, usize)> = None;
    for c in 20..=(n - 20) {
        let (lm, rm) = (i64::from(pref[c]), total - i64::from(pref[c]));
        let (num, den) = (
            (rm * c as i64 - lm * (n - c) as i64).abs(),
            (c * (n - c)) as i64,
        );
        let better =
            best.is_none_or(|(bn, bd, _)| (num as i128 * bd as i128) > (bn as i128 * den as i128));
        if better {
            best = Some((num, den, c));
        }
    }
    let (num, den, c) = best?;
    let (lm, rm) = (pref[c], pref[n] - pref[c]);
    (num * 20 >= den && (u64::from(lm) * 25 >= c as u64 || u64::from(rm) * 25 >= (n - c) as u64))
        .then_some(off + c)
}
