//! Find an unbridged gap between two mate-span populations.
//! A single genome has original pairs crossing each interior point, while a
//! head-to-tail fusion of two independently sampled genomes leaves a gap no
//! pair spans. Only placements on the candidate itself are used.
use super::INSERT_MAX;
mod compare;
mod window;
use self::compare::compare;
#[cfg(feature = "independent-fusion-split")]
pub(super) use window::junction as window_junction;

// Each flank must carry at least one fifth of the spanning pairs. With no
// crossing pairs this keeps the smaller flank at a quarter of the larger.
const SHARE: usize = 5;
// Ignore tiny inputs and flanks too short to stand as contigs themselves.
// A junction is only credible when most reads placed uniquely at all.
const MIN_PAIRS: usize = 1000;
const FLANK: usize = 500;

pub(super) fn junction(spans: &[(usize, usize)], length: usize) -> Option<usize> {
    if spans.len() < MIN_PAIRS || length < 2 * FLANK {
        return None;
    }
    let mut delta = vec![0i64; length + 1];
    let mut left = vec![0usize; length + 2];
    let mut right = vec![0usize; length + 2];
    for &(lo, hi) in spans {
        if lo >= hi || hi > length {
            continue;
        }
        delta[lo] += 1;
        delta[hi] -= 1;
        left[hi] += 1;
        right[lo] += 1;
    }
    for i in 1..=length {
        left[i] += left[i - 1];
    }
    for i in (0..length).rev() {
        right[i] += right[i + 1];
    }
    let mut best = None;
    let (mut crossing, mut run) = (0i64, None);
    for j in 0..=length {
        crossing += delta[j];
        match (crossing, run) {
            (0, None) => run = Some((j, j)),
            (0, Some((start, _))) => run = Some((start, j)),
            (_, Some(gap)) => {
                best = compare(best, &left, &right, gap, spans.len(), length);
                run = None;
            }
            _ => {}
        }
    }
    match run {
        Some(gap) => compare(best, &left, &right, gap, spans.len(), length),
        None => best,
    }
}
