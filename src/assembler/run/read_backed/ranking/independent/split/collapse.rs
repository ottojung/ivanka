//! Split a single primary at a junction made through a collapsed repeat.
//!
//! When the two flanks of a genome share an exact terminal repeat longer
//! than K (for example the two HIV LTR copies), the graph can join one
//! flank's end to the other flank's start through the single collapsed
//! copy. Original pairs from each flank then stop inside that copy: pairs
//! of one flank end in it and pairs of the other begin in it, so no pair
//! brackets the copy with margin on both sides, while everywhere else in
//! the genome many pairs do. Splitting in the middle of that window gives
//! back the two flanks, each keeping less than K of the repeat so no
//! downstream join through it remains. Only read placements on the emitted
//! sequence are used, so the decision is reference-blind.
#[cfg(test)]
use super::fixtures;
use super::profile::spans;
use super::{Entry, Reads};
use depth::Profile;
pub(in super::super::super) use emit::collapsed;

#[cfg(test)]
mod bounds;
mod depth;
mod emit;
#[cfg(test)]
mod tests;

/// Margin each pair must reach beyond a point to count as bracketing it.
/// Longer than the terminal repeats seen in collapsed joins (about 44 nt).
const MARGIN: usize = 60;
/// Each piece must stand as a contig of its own.
const FLANK: usize = 1000;
/// A junction is only credible with many uniquely placed pairs.
const MIN_PAIRS: usize = 1000;
/// Each side must carry at least a fifth of the placed pairs.
const SHARE: usize = 5;
/// Bracketing depth both next to the window, so sparse sampling of a
/// single genome never reads as a junction.
const MIN_DEPTH: usize = 20;
const WINDOW: usize = 500;

pub(super) fn point(spans: &[(usize, usize)], length: usize) -> Option<usize> {
    if spans.len() < MIN_PAIRS || length < 2 * FLANK + 2 * WINDOW {
        return None;
    }
    let profile = Profile::new(spans, length);
    let mut best: Option<(usize, usize)> = None;
    let mut p = FLANK;
    while p < length - FLANK {
        if profile.depth[p] != 0 {
            p += 1;
            continue;
        }
        let mut q = p;
        while q + 1 < length - FLANK && profile.depth[q + 1] == 0 {
            q += 1;
        }
        let narrow = q - p <= 2 * MARGIN;
        let balance = profile.ends[p].min(profile.starts[q]);
        let deep = profile
            .mean(p - WINDOW, WINDOW)
            .min(profile.mean(q + 1, WINDOW))
            >= MIN_DEPTH;
        let shared = balance * SHARE >= spans.len();
        if narrow && deep && shared && best.is_none_or(|(_, b)| balance > b) {
            best = Some(((p + q).div_ceil(2), balance));
        }
        p = q + 1;
    }
    best.map(|(point, _)| point)
}
