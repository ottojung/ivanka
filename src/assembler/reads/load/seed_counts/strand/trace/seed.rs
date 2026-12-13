//! One record per rejected seed k-mer.

use super::classify::classify;
use super::{Coordinates, COPY_CAP};

pub(crate) fn seed(coordinates: &Coordinates, key: u64, reads: u32) {
    let Some(entries) = coordinates.support.get(&key) else {
        return;
    };
    let mut groups: Vec<(u32, u64, u32)> = entries
        .iter()
        .map(|&(molecule, at)| {
            let copies = coordinates
                .copies
                .get(&(molecule, at))
                .copied()
                .unwrap_or(0);
            (molecule, at, copies)
        })
        .collect();
    groups.sort_unstable();
    let (reason, molecules, coords, max, over) = classify(&groups);
    let text = groups
        .iter()
        .map(|(m, a, c)| format!("{m}:{a}:{c}"))
        .collect::<Vec<_>>()
        .join(",");
    eprintln!(
        "SEEDDEC k={key:016x} reads={reads} cap={COPY_CAP} entries={} molecules={molecules} coordinates={coords} maxcopies={max} over={over} reason={reason} groups={text}",
        groups.len()
    );
}
