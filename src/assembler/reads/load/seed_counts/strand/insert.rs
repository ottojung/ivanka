//! Mate-overlap insert estimate without a reference.

mod geometry;
use self::geometry::{matches, overlap};

const ANCHOR: usize = 14;
const MIN_OVERLAP: usize = 16;
const MAX_ANCHORS: usize = 4;

/// Estimate the fragment insert from the mate overlap without any reference.
/// The reverse complement of the second mate starts `insert - second.len()`
/// bases into the first mate. Error-free anchors vote for that shift; the
/// best-voted shift is then verified by match fraction. Returns `None` when
/// the mates do not overlap enough to decide.
pub(super) fn insert(first: &[u8], second: &[u8]) -> Option<usize> {
    let decided = decide(first, second);
    #[cfg(feature = "umi-decision-trace")]
    super::trace::insert(first.len(), second.len(), decided);
    decided
}

fn decide(first: &[u8], second: &[u8]) -> Option<usize> {
    if first.len() < ANCHOR || second.len() < ANCHOR {
        return None;
    }
    let mut best: Option<(usize, isize)> = None;
    let mut tried = 0;
    // The overlap sits at the 3' end of the first mate for ordinary inserts,
    // so anchors are tried from the end to find it in one lookup.
    for i in (0..=first.len() - ANCHOR).rev().step_by(ANCHOR) {
        if tried >= MAX_ANCHORS {
            break;
        }
        let anchor =
            |j: usize| (0..ANCHOR).all(|t| first[i + t] == geometry::mate_base(second, j + t));
        let Some(j) = (0..=second.len() - ANCHOR).find(|&j| anchor(j)) else {
            continue;
        };
        tried += 1;
        let shift = i as isize - j as isize;
        let matched = matches(first, second, shift);
        if best.is_none_or(|(most, _)| matched > most) {
            best = Some((matched, shift));
        }
    }
    let (matched, shift) = best?;
    let length = overlap(first.len(), second.len(), shift);
    if length < MIN_OVERLAP || matched * 10 < length * 7 {
        return None;
    }
    let total = shift + second.len() as isize;
    (total > super::K as isize).then_some(total as usize)
}
