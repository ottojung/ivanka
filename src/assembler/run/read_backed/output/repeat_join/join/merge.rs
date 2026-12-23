//! Build the joined sequence from the union of two collinear spans.

use super::overlap::Overlap;

/// Concatenate both pieces in haplotype order: `y` supplies the sequence
/// left of `x`, then `x`, then `y` supplies the sequence right of `x`.
/// The overlap is kept once because `x` already carries it.
pub(super) fn merge(x: &[u8], y: &[u8], ov: &Overlap) -> Vec<u8> {
    let d = ov.x0 as i64 - ov.y0 as i64;
    let mut out = Vec::with_capacity(x.len() + y.len());
    if d < 0 {
        out.extend_from_slice(&y[..(-d) as usize]);
    }
    out.extend_from_slice(x);
    if d + y.len() as i64 > x.len() as i64 {
        out.extend_from_slice(&y[(x.len() as i64 - d) as usize..]);
    }
    out
}
