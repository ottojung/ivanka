//! Group placements by coordinate, then union Hamming-1 error-split UMIs.

use super::hamming::{find, hamming, union};
use super::ABUNDANCE_RATIO;
use std::collections::BTreeMap;

/// One collapsed placement group at one coordinate: its member molecule ids
/// and their summed copies.
pub(super) struct Component {
    pub(super) at: u64,
    pub(super) molecules: Vec<u32>,
    pub(super) copies: u32,
}

pub(super) fn merge(
    members: &[(u32, u32)],
    molecule_umis: &[String],
    at: u64,
) -> BTreeMap<usize, Component> {
    let mut parent: Vec<usize> = (0..members.len()).collect();
    for i in 0..members.len() {
        for j in i + 1..members.len() {
            let (Some(left), Some(right)) = (
                molecule_umis.get(members[i].0 as usize),
                molecule_umis.get(members[j].0 as usize),
            ) else {
                continue;
            };
            let (a, b) = (members[i].1, members[j].1);
            if hamming(left, right) != 1 || a.max(b) < ABUNDANCE_RATIO * a.min(b) {
                continue;
            }
            #[cfg(any(feature = "umi-decision-trace", feature = "umi-collapse-trace"))]
            eprintln!(
                "UMICOLLAPSE at={at} keep={} merge={} copies={a}x{b}",
                members[i].0.min(members[j].0),
                members[i].0.max(members[j].0)
            );
            union(&mut parent, i, j);
        }
    }
    let mut roots: BTreeMap<usize, Component> = BTreeMap::new();
    for (index, &(molecule, copies)) in members.iter().enumerate() {
        let entry = roots
            .entry(find(&mut parent, index))
            .or_insert_with(|| Component {
                at,
                molecules: Vec::new(),
                copies: 0,
            });
        entry.molecules.push(molecule);
        entry.copies += copies;
    }
    roots
}
