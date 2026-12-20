mod constructor;
mod prepend;
mod scan;
use super::cycle::{next_anchor, repeats, CYCLE_MATCH, CYCLE_MIN_SPACING};
use super::FastMap;

// Scanned anchors stay valid across growth at either end. Positions are kept
// relative to an origin that moves with each left prepend, so the result is
// the one an exact full rescan of the whole contig would return.
// A repeat found wholly inside the already assembled path must never erase
// that path's phased sequence when a new extension triggers a cycle scan.
pub(crate) fn cycle_cut_keeps_prior_path(cut: usize, left: usize, prior: usize) -> bool {
    cut >= left.saturating_add(prior)
}

pub(crate) struct CycleTracker {
    /// Every scanned position of each anchor, ascending, as `actual - shift`.
    seen: FastMap<u64, Vec<i64>>,
    shift: i64,
    scanned: usize,
}
impl CycleTracker {
    /// `prepended` is the number of bases added at the left end since the
    /// previous call on this contig (0 when it only grew on the right).
    pub(crate) fn check(
        &mut self,
        seq: &[u8],
        k: usize,
        encode: fn(&[u8]) -> Option<u64>,
        prepended: usize,
    ) -> Option<usize> {
        if seq.len() < CYCLE_MIN_SPACING + CYCLE_MATCH {
            *self = Self::new();
            return None;
        }
        if prepended > 0 && self.scanned > 0 {
            return self.prepend(seq, k, encode, prepended);
        }
        if prepended > 0 {
            *self = Self::new();
        }
        self.scan_from(seq, k, encode, self.scanned)
    }
}
