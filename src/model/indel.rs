use super::anchor::emit_base;

/// Log-probability of an indel of `len` bases.
fn gap(len: usize) -> f64 {
    1e-4f64.ln() + (len.saturating_sub(1)) as f64 * 0.5f64.ln()
}

/// Emission of `read` whose start sits at contig offset `left` and whose
/// end sits at `right`, with one indel between at the best place: a
/// deletion from the read when `right > left`, an insertion when less.
pub(super) fn split(seq: &[u8], read: &[u8], left: usize, right: usize) -> f64 {
    let n = read.len();
    let at = |offset: usize, j: usize| emit_base(seq.get(offset + j), read[j]);
    let mut prefix = vec![0.0; n + 1];
    let mut suffix = vec![0.0; n + 1];
    for j in 0..n {
        prefix[j + 1] = prefix[j] + at(left, j);
        suffix[n - j - 1] = suffix[n - j] + at(right, n - j - 1);
    }
    let inserted = left.saturating_sub(right);
    let len = left.abs_diff(right);
    (0..=n.saturating_sub(inserted))
        .map(|s| prefix[s] + inserted as f64 * 0.25f64.ln() + suffix[s + inserted])
        .fold(f64::NEG_INFINITY, f64::max)
        + gap(len)
}
