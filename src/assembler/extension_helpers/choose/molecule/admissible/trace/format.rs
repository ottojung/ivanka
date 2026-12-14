//! Grouping and rendering shared by the extension trace records.

use super::COPY_CAP;
use std::collections::BTreeSet;

pub(super) type Group = (u32, u64, u32);

pub(super) fn groups(placements: &[(u32, u64)]) -> Vec<Group> {
    let mut out: Vec<Group> = Vec::new();
    for &(molecule, at) in placements {
        match out.last_mut() {
            Some((last, there, copies)) if *last == molecule && *there == at => *copies += 1,
            _ => out.push((molecule, at, 1)),
        }
    }
    out
}

pub(super) fn summary(groups: &[Group]) -> (usize, usize, u32, usize) {
    let molecules = groups.iter().map(|g| g.0).collect::<BTreeSet<_>>().len();
    let coordinates = groups.iter().map(|g| g.1).collect::<BTreeSet<_>>().len();
    let max = groups.iter().map(|g| g.2).max().unwrap_or(0);
    let over = groups.iter().filter(|g| g.2 > COPY_CAP).count();
    (molecules, coordinates, max, over)
}

pub(super) fn text(groups: &[Group]) -> String {
    groups
        .iter()
        .map(|(m, a, c)| format!("{m}:{a}:{c}"))
        .collect::<Vec<_>>()
        .join(",")
}
