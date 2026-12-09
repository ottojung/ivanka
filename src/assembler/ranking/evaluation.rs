use super::redundancy;
use super::HashMap;

// Read-support classification must never depend on alignment references.
pub(super) fn evaluate(
    seq: &[u8],
    support: usize,
    retained: &[Vec<u8>],
    retained_support: &[usize],
    sampled: &HashMap<u64, u32>,
) -> (usize, usize, bool, bool) {
    let (valid, shared, short_shadow) = redundancy::overlap(seq, retained);
    let snv =
        redundancy::is_supported_alternative(seq, support, retained, retained_support, sampled);
    (valid, shared, short_shadow, snv)
}
