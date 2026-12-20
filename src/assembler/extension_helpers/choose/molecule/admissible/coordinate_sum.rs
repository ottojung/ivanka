//! Amplification-bias model: copies are summed per placement coordinate.
//!
//! The ordinary extension gate groups by `(molecule, coordinate)` and treats
//! two different molecules as independent evidence even when they sit at the
//! same coordinate.  A UMI sequencing error splits one amplified molecule
//! into several molecule ids at its one coordinate, so that grouping can
//! mistake amplification for independent fragments.  Here the group key is
//! the coordinate alone: every copy observed at a coordinate belongs to the
//! same placement, whatever UMI token it carries.  A coordinate is eligible
//! when its summed copy count does not exceed [`COPY_CAP`], and a base is
//! admissible when at least two distinct coordinates are eligible.
//!
//! This is a default-off experiment, not a production rule.  It ignores
//! molecule identity entirely, so a coordinate shared by genuinely
//! independent fragments is still one coordinate (a declared tradeoff), and
//! two coordinates of one molecule are treated as independent evidence (the
//! hypothesis under test).

use super::cap::COPY_CAP;
use std::collections::BTreeMap;

/// Sum copies by coordinate and require two eligible coordinates.
pub(super) fn gate(placements: &[(u32, u64)]) -> bool {
    let mut by_coordinate: BTreeMap<u64, u32> = BTreeMap::new();
    for &(_, at) in placements {
        *by_coordinate.entry(at).or_default() += 1;
    }
    by_coordinate
        .values()
        .filter(|&&copies| copies <= COPY_CAP)
        .count()
        >= 2
}

#[cfg(test)]
mod tests;
