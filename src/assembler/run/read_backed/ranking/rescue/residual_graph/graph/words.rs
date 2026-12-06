/// Exact canonical 32-mers, including their original start coordinates.
pub(in super::super) fn canonical(seq: &[u8]) -> impl Iterator<Item = (usize, u64)> + '_ {
    seq.iter()
        .enumerate()
        .scan((0u64, 0u64, 0usize), |(f, r, n), (i, b)| {
            let d = match b {
                b'A' => 0,
                b'C' => 1,
                b'G' => 2,
                b'T' => 3,
                _ => {
                    *f = 0;
                    *r = 0;
                    *n = 0;
                    return Some(None);
                }
            };
            *f = (*f << 2) | d;
            *r = (*r >> 2) | ((3 - d) << 62);
            *n += 1;
            Some((*n >= 32).then(|| (i - 31, (*f).min(*r))))
        })
        .flatten()
}
