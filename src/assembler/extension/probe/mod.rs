mod filter;
mod refs;
mod wrap;
use super::{choose_with_fork, rc, Fork, HashSet, Reads, MAX_EXTENSION};
pub(crate) use refs::Probe;
use refs::View;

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
    // A shallow sample's ends take the thin-sample column rule too. Ends of
    // 13- and 30-fold samples stopped where two or three reads agreed below
    // the usual cover; with the rule 4 more of 22 thin-sample cases rebuild.
    let counts = &reads.seed_counts;
    let thin = (counts.thin() || counts.shallow()) && min_ratio == 1;
    let choose = |v: &[&[u8]]| choose_with_fork(v, min_cov, min_ratio, MAX_EXTENSION, thin);
    let (right, right_fork) = choose(&right_view.0);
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
    let (mut left_rc, left_fork) = choose(&left_view.0);
    let mut right = right;
    if reads.seed_counts.thin() {
        wrap::drop_held(seq, &mut right, &mut left_rc);
    }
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
