//! A repeated overlap may have pairs crossing every point but none spanning
//! the entire overlap. Inspect full read-length windows instead, requiring
//! substantial independent pair populations outside the unsupported interval.
mod counts;
#[cfg(test)]
mod tests;
#[cfg(test)]
use super::junction as point_junction;
use super::{FLANK, INSERT_MAX, MIN_PAIRS, SHARE};

pub(in super::super) fn junction(
    spans: &[(usize, usize)],
    length: usize,
    width: usize,
) -> Option<usize> {
    if spans.len() < MIN_PAIRS || !(2..=INSERT_MAX).contains(&width) || length < 2 * FLANK + width {
        return None;
    }
    let counts = counts::build(spans, length, width);
    let last = length - FLANK - width;
    let (mut start, mut best) = (None, None);
    // Include one sentinel to close a run at the last admissible window.
    for i in FLANK..=last + 1 {
        if i <= last && counts.windows[i] == 0 {
            start.get_or_insert(i);
        } else if let Some(lo) = start.take() {
            let hi = i - 1 + width;
            let balance = counts.left[lo].min(counts.right[hi]);
            if hi - lo <= INSERT_MAX
                && balance * SHARE >= spans.len()
                && best.is_none_or(|(old, _)| balance > old)
            {
                best = Some((balance, lo + (hi - lo) / 2));
            }
        }
    }
    best.map(|(_, point)| point)
}
