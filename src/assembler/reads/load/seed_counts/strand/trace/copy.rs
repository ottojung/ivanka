//! Full per-placement copy map, dumped once per arm.

use super::{Copies, COPY_CAP};

pub(crate) fn distribution(copies: &Copies) {
    let mut rows: Vec<_> = copies.iter().map(|(&(m, a), &c)| (m, a, c)).collect();
    rows.sort_unstable();
    let max = rows.iter().map(|row| row.2).max().unwrap_or(0);
    let over = rows.iter().filter(|row| row.2 > COPY_CAP).count();
    let groups = rows
        .iter()
        .map(|(m, a, c)| format!("{m}:{a}:{c}"))
        .collect::<Vec<_>>()
        .join(",");
    eprintln!(
        "COPYDIST entries={} cap={COPY_CAP} maxcopies={max} over={over} groups={groups}",
        rows.len()
    );
}
