pub(super) fn cost(a: &[(usize, u8)], b: &[(usize, u8)], right_len: usize) -> u8 {
    let mut best = 5;
    for &(x, n) in a {
        let start = b.partition_point(|&(y, _)| y < x);
        for &(y, m) in &b[start..] {
            if y + right_len - x > 2000 {
                break;
            }
            best = best.min(n + m);
            if best == 0 {
                return 0;
            }
        }
    }
    best
}
