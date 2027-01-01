/// Band of the gapped alignment: at most this many net inserted or missing
/// bases between the seed and the contig end.
const BAND: usize = 4;

/// Align the read's whole overlap, from `q` on the contig and `pos` on the
/// read to the contig end, with inserted and missing bases allowed, and
/// return what the read has beyond the end. At most one edit in 25 bases
/// of the overlap, and never fewer than two.
pub(super) fn suffix<'a>(contig: &[u8], read: &'a [u8], q: usize, pos: usize) -> Option<&'a [u8]> {
    let (c, r) = (&contig[q..], &read[pos..]);
    let (n, m) = (c.len(), r.len());
    let wide = |j: usize, i: usize| j + BAND < i || j > i + BAND;
    let mut prev: Vec<usize> = (0..=m)
        .map(|j| if j > BAND { usize::MAX / 2 } else { j })
        .collect();
    for i in 1..=n {
        let mut cur = vec![usize::MAX / 2; m + 1];
        cur[0] = if i <= BAND { i } else { usize::MAX / 2 };
        for j in 1..=m {
            if wide(j, i) {
                continue;
            }
            let diagonal = prev[j - 1] + usize::from(c[i - 1] != r[j - 1]);
            cur[j] = diagonal.min(prev[j] + 1).min(cur[j - 1] + 1);
        }
        prev = cur;
    }
    let limit = (n / 25).max(2);
    let (cost, end) = (n.saturating_sub(BAND)..=(n + BAND).min(m))
        .map(|j| (prev[j], j.abs_diff(n), j))
        .min()
        .map(|(cost, _, j)| (cost, j))?;
    (cost <= limit && end < m).then(|| &r[end..])
}

#[cfg(test)]
#[path = "gapped_tests.rs"]
mod gapped_tests;
