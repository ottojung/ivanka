use super::phase_change::change_point;

/// The literal prefix-vector definition the incremental scan replaced.
fn reference(seq: &[u8], read: &[u8], off: usize) -> Option<usize> {
    let n = read.len();
    if n < 40 {
        return None;
    }
    let mut prefix = vec![0u32; n + 1];
    for (i, base) in read.iter().enumerate() {
        prefix[i + 1] = prefix[i] + u32::from(*base != seq[off + i]);
    }
    let total = prefix[n] as i64;
    let mut best: Option<(i64, i64, usize)> = None;
    for c in 20..=(n - 20) {
        let (left, right) = (i64::from(prefix[c]), total - i64::from(prefix[c]));
        let (num, den) = (
            (right * c as i64 - left * (n - c) as i64).abs(),
            (c * (n - c)) as i64,
        );
        let better =
            best.is_none_or(|(bn, bd, _)| (num as i128 * bd as i128) > (bn as i128 * den as i128));
        if better {
            best = Some((num, den, c));
        }
    }
    let (num, den, c) = best?;
    let (left, right) = (prefix[c], prefix[n] - prefix[c]);
    let dirty = u64::from(left) * 25 >= c as u64 || u64::from(right) * 25 >= (n - c) as u64;
    (num * 20 >= den && dirty).then_some(off + c)
}

#[test]
fn incremental_scan_matches_the_prefix_reference() {
    let mut rng = 0x9e37_79b9_7f4a_7c15_u64;
    let mut next = || {
        rng ^= rng << 13;
        rng ^= rng >> 7;
        rng ^= rng << 17;
        rng
    };
    for _ in 0..300 {
        let n = 40 + next() as usize % 220;
        let read: Vec<u8> = (0..n).map(|_| b"ACGTN"[next() as usize % 5]).collect();
        let seq: Vec<u8> = (0..n + 49).map(|_| b"ACGTN"[next() as usize % 5]).collect();
        let off = next() as usize % 50;
        assert_eq!(
            change_point(&seq, &read, off),
            reference(&seq, &read, off),
            "n={n} off={off}"
        );
    }
}
