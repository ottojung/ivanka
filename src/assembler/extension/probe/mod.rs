mod refs;
use super::{choose_with_limit, rc, Reads, MAX_EXTENSION};

// Read overhang observations are scoped to the exact contig ends being probed.
type View<'a> = (Vec<&'a [u8]>, Vec<u32>);
pub(super) struct Probe<'a> {
    right_view: View<'a>,
    left_view: View<'a>,
    pub(super) right: Vec<u8>,
    pub(super) left: Vec<u8>,
    pub(super) left_rc: Vec<u8>,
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
) -> Probe<'a> {
    let right_view = if right_stalled {
        View::default()
    } else {
        reads.overhang_view(&reads.cached_overhangs(seq))
    };
    let right = choose_with_limit(&right_view.0, min_cov, min_ratio, MAX_EXTENSION);
    let left_view = if left_stalled {
        View::default()
    } else {
        reads.overhang_view(&reads.cached_overhangs(&rc(&seq[..seq.len().min(reads.max_read_len)])))
    };
    let left_rc = choose_with_limit(&left_view.0, min_cov, min_ratio, MAX_EXTENSION);
    let left = rc(&left_rc);
    Probe {
        right_view,
        left_view,
        right,
        left,
        left_rc,
    }
}
