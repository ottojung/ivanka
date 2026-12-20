//! Structural classification shared by the traced gate records.

use super::{evidence, COPY_CAP};

/// `reason` names the first structural obstacle: no placement under the cap
/// (`cap`), eligible placements from one molecule only (`single-molecule`),
/// or eligible placements from several molecules at one coordinate
/// (`single-coordinate`).
pub(super) fn classify(groups: &[(u32, u64, u32)]) -> (&'static str, usize, usize, u32, usize) {
    use std::collections::BTreeSet;
    let molecules = groups.iter().map(|g| g.0).collect::<BTreeSet<_>>().len();
    let coordinates = groups.iter().map(|g| g.1).collect::<BTreeSet<_>>().len();
    let max = groups.iter().map(|g| g.2).max().unwrap_or(0);
    let over = groups.iter().filter(|g| g.2 > COPY_CAP).count();
    let eligible = || groups.iter().filter(|g| evidence(g.2) <= COPY_CAP);
    let reason = if eligible().next().is_none() {
        "cap"
    } else {
        let mols = eligible().map(|g| g.0).collect::<BTreeSet<_>>().len();
        let coords = eligible().map(|g| g.1).collect::<BTreeSet<_>>().len();
        if mols < 2 {
            "single-molecule"
        } else if coords < 2 {
            "single-coordinate"
        } else {
            "admissible"
        }
    };
    (reason, molecules, coordinates, max, over)
}
