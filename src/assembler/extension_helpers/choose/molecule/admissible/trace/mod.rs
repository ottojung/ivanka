//! One record per extension coordinate decision (stderr only).

mod format;

use super::cap::{evidence, COPY_CAP};
use format::{groups, summary, text};

#[cfg(feature = "umi-decision-trace")]
pub(super) fn record(placements: &[(u32, u64)]) {
    let groups = groups(placements);
    let (molecules, coordinates, max, over) = summary(&groups);
    let eligible = groups
        .iter()
        .filter(|g| evidence(g.2) <= COPY_CAP)
        .collect::<Vec<_>>();
    let reason = if eligible.is_empty() {
        "cap"
    } else if eligible
        .iter()
        .map(|g| g.0)
        .collect::<std::collections::BTreeSet<_>>()
        .len()
        < 2
    {
        "single-molecule"
    } else if eligible
        .iter()
        .map(|g| g.1)
        .collect::<std::collections::BTreeSet<_>>()
        .len()
        < 2
    {
        "single-coordinate"
    } else {
        "admissible"
    };
    eprintln!(
        "EXTDEC cap={COPY_CAP} entries={} molecules={molecules} coordinates={coordinates} maxcopies={max} over={over} reason={reason} groups={}",
        groups.len(),
        text(&groups)
    );
}

pub(super) fn record_all(placements: &[(u32, u64)], accepted: bool) {
    let groups = groups(placements);
    let (molecules, coordinates, max, over) = summary(&groups);
    eprintln!(
        "EXTALL accepted={accepted} cap={COPY_CAP} entries={} molecules={molecules} coordinates={coordinates} maxcopies={max} over={over} groups={}",
        groups.len(),
        text(&groups)
    );
}
