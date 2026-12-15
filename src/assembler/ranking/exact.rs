// Exact duplicates add no sequence evidence: the identical contig is already
// retained. This is a minimality property, independent of read support.
#[cfg(feature = "exact-duplicate-minimality-experiment")]
pub(super) const EXACT_MINIMALITY: bool = true;
#[cfg(not(feature = "exact-duplicate-minimality-experiment"))]
pub(super) const EXACT_MINIMALITY: bool = false;

pub(super) fn duplicate(seq: &[u8], retained: &[Vec<u8>]) -> bool {
    retained.iter().any(|prior| prior == seq)
}
