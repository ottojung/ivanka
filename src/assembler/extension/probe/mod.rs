mod filter;
mod refs;
use super::{choose_with_fork, rc, Fork, HashSet, Reads, MAX_EXTENSION};

// Read overhang observations are scoped to the exact contig ends being probed.
type View<'a> = (Vec<&'a [u8]>, Vec<u32>);
pub(super) struct Probe<'a> {
    right_view: View<'a>,
    left_view: View<'a>,
    pub(super) right: Vec<u8>,
    pub(super) left: Vec<u8>,
    pub(super) left_rc: Vec<u8>,
    pub(super) right_fork: Option<Fork>,
    pub(super) left_fork: Option<Fork>,
}

/// Probe both contig ends using the same read evidence and extension limits.
/// Borrowing immutable read storage keeps suffixes valid even after eviction.
pub(super) fn scan<'a>(
    seq: &[u8],
    reads: &'a Reads,
    right_stalled: bool,
    left_stalled: bool,
    min_cov: usize,
    min_ratio: usize,
    blocked: Option<&HashSet<u32>>,
) -> Probe<'a> {
    let right_view = if right_stalled {
        View::default()
    } else {
        filter::view(reads.overhang_view(&reads.cached_overhangs(seq)), blocked)
    };
    let (right, right_fork) = choose_with_fork(&right_view.0, min_cov, min_ratio, MAX_EXTENSION);
    let left_view = if left_stalled {
        View::default()
    } else {
        filter::view(
            reads.overhang_view(
                &reads.cached_overhangs(&rc(&seq[..seq.len().min(reads.max_read_len)])),
            ),
            blocked,
        )
    };
    let (left_rc, left_fork) = choose_with_fork(&left_view.0, min_cov, min_ratio, MAX_EXTENSION);
    let left = rc(&left_rc);
    Probe {
        right_view,
        left_view,
        right,
        left,
        left_rc,
        right_fork,
        left_fork,
    }
}
