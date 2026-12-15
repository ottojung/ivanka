//! Bucket placements by coordinate before the per-coordinate UMI collapse.

use super::components::{merge, Component};
use std::collections::BTreeMap;

pub(super) fn components(placements: &[(u32, u64)], molecule_umis: &[String]) -> Vec<Component> {
    let mut grouped: BTreeMap<(u32, u64), u32> = BTreeMap::new();
    for &(molecule, at) in placements {
        *grouped.entry((molecule, at)).or_default() += 1;
    }
    let mut by_coordinate: BTreeMap<u64, Vec<(u32, u32)>> = BTreeMap::new();
    for ((molecule, at), copies) in grouped {
        by_coordinate
            .entry(at)
            .or_default()
            .push((molecule, copies));
    }
    by_coordinate
        .into_iter()
        .flat_map(|(at, members)| merge(&members, molecule_umis, at).into_values())
        .collect()
}
