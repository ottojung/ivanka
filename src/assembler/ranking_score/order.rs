use std::cmp::Ordering;
use std::collections::HashSet;

/// Read evidence first, then the reserved span favorite, then support density.
pub(super) fn compare(
    a: &(usize, (Vec<u8>, usize)),
    b: &(usize, (Vec<u8>, usize)),
    favorites: &HashSet<usize>,
    protected: usize,
) -> Ordering {
    let a_span = favorites.contains(&a.0);
    let b_span = favorites.contains(&b.0);
    let a_protected = a.0 < protected;
    let b_protected = b.0 < protected;
    // Approximate read support per assembled base, to avoid rewarding
    // overextended paths purely for being long. Compare ratios using
    // multiplication rather than truncating integer division.
    let a_score = (a.1 .1 as u128) * (b.1 .0.len() as u128);
    let b_score = (b.1 .1 as u128) * (a.1 .0.len() as u128);
    b_protected
        .cmp(&a_protected)
        .then_with(|| b_span.cmp(&a_span))
        .then_with(|| b_score.cmp(&a_score))
        .then_with(|| b.1 .1.cmp(&a.1 .1))
        .then_with(|| b.1 .0.len().cmp(&a.1 .0.len()))
        .then_with(|| a.1 .0.cmp(&b.1 .0))
}
