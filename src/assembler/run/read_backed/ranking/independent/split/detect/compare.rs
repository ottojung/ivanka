//! Keep only gaps that are narrow, interior and supported on both flanks.
use super::{FLANK, INSERT_MAX, SHARE};

pub(super) fn compare(
    best: Option<usize>,
    left: &[usize],
    right: &[usize],
    (start, end): (usize, usize),
    total: usize,
    length: usize,
) -> Option<usize> {
    if end - start > INSERT_MAX || start < FLANK || end + FLANK > length {
        return best;
    }
    // No pair constrains the gap interior. Keep the stronger flank intact
    // and trim the weaker one at the adjacent gap edge.
    let point = if right[start] >= left[start] {
        start
    } else {
        end
    };
    let balance = left[point].min(right[point]);
    if balance * SHARE < total {
        return best;
    }
    match best {
        Some(old) if left[old].min(right[old]) >= balance => Some(old),
        _ => Some(point),
    }
}
