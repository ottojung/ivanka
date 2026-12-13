//! One record per rejected extension coordinate set.

use super::COPY_CAP;

pub(super) fn record(placements: &[(u32, u64)]) {
    use std::collections::BTreeSet;
    let mut groups: Vec<(u32, u64, u32)> = Vec::new();
    for &(molecule, at) in placements {
        match groups.last_mut() {
            Some((last, there, copies)) if *last == molecule && *there == at => *copies += 1,
            _ => groups.push((molecule, at, 1)),
        }
    }
    let molecules = groups.iter().map(|g| g.0).collect::<BTreeSet<_>>().len();
    let coordinates = groups.iter().map(|g| g.1).collect::<BTreeSet<_>>().len();
    let max = groups.iter().map(|g| g.2).max().unwrap_or(0);
    let over = groups.iter().filter(|g| g.2 > COPY_CAP).count();
    let eligible = || groups.iter().filter(|g| g.2 <= COPY_CAP);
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
    let text = groups
        .iter()
        .map(|(m, a, c)| format!("{m}:{a}:{c}"))
        .collect::<Vec<_>>()
        .join(",");
    eprintln!(
        "EXTDEC cap={COPY_CAP} entries={} molecules={molecules} coordinates={coordinates} maxcopies={max} over={over} reason={reason} groups={text}",
        groups.len()
    );
}
