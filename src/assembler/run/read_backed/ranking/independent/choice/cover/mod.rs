//! Reference-blind fallback for candidates sharing much of their pair evidence.
//! Select existing paths only; no new joins, bases, or inference of long-range
//! phase. The pair counts are an evidence criterion, not a proof of abundance.
use super::{Entry, Statistics, K};
#[cfg(feature = "diverse-pair-augment-experiment")]
mod augment;
#[cfg(feature = "diverse-pair-augment-experiment")]
mod augment_search;
#[cfg(all(test, feature = "diverse-pair-augment-experiment"))]
mod augment_tests;
mod fit;
mod replace;
mod search;
pub(in super::super) use replace::replace;

/// Add diverse pair witnesses; the default build leaves the selection as is.
pub(in super::super) fn augment_pair(
    o: &[Entry],
    c: &[Vec<u8>],
    e: &[bool],
    m: &[u16],
    p: usize,
    x: &mut Vec<Vec<u8>>,
) {
    #[cfg(feature = "diverse-pair-augment-experiment")]
    augment::apply(o, c, e, m, p, x);
    #[cfg(not(feature = "diverse-pair-augment-experiment"))]
    let _ = (o, c, e, m, p, x);
}
