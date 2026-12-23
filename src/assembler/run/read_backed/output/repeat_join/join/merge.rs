//! Build the joined sequence from two pieces and their overlap.

use super::overlap::Overlap;

/// Concatenate both pieces in haplotype order, keeping one copy of the
/// overlap. `x` and `y` must already be in the orientation the overlap
/// was measured in.
pub(super) fn merge(x: &[u8], y: &[u8], ov: &Overlap) -> Vec<u8> {
    let d = ov.x0 as i64 - ov.y0 as i64;
    let mut out = Vec::with_capacity(x.len() + y.len());
    if d < 0 {
        out.extend_from_slice(&y[..ov.y0]);
    }
    out.extend_from_slice(&x[..ov.x0 + ov.len]);
    out.extend_from_slice(&y[ov.y0 + ov.len..]);
    out
}
