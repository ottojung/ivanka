/// Diagnostic copy-support trace for the two admissibility gates. It writes
/// only to stderr and is compiled only for the `umi-copy-trace` experiment,
/// so a traced build must still produce byte-identical FASTA output.
#[cfg(feature = "umi-copy-trace")]
fn report(site: &str, label: &str, groups: &[(u32, u64, u32)]) {
    use std::collections::BTreeSet;
    let molecules = groups.iter().map(|g| g.0).collect::<BTreeSet<_>>().len();
    let coordinates = groups.iter().map(|g| g.1).collect::<BTreeSet<_>>().len();
    let max = groups.iter().map(|g| g.2).max().unwrap_or(0);
    let entries = groups
        .iter()
        .map(|(m, a, c)| format!("{m}:{a}:{c}"))
        .collect::<Vec<_>>()
        .join(",");
    eprintln!(
        "COPYTRACE {site} {label} entries={} molecules={molecules} coordinates={coordinates} maxcopies={max} groups={entries}",
        groups.len()
    );
}

#[cfg(feature = "umi-copy-trace")]
pub(crate) fn seed(key: u64, reads: u32, entries: &[(u32, u64)], copies: impl Fn(u32, u64) -> u32) {
    let mut groups: Vec<_> = entries
        .iter()
        .map(|&(molecule, at)| (molecule, at, copies(molecule, at)))
        .collect();
    groups.sort_unstable();
    report("seed", &format!("k={key:016x} reads={reads}"), &groups);
}

#[cfg(feature = "umi-copy-trace")]
pub(crate) fn extension(step: usize, base: u8, reads: usize, placements: &[(u32, u64)]) {
    let mut sorted = placements.to_vec();
    sorted.sort_unstable();
    let mut groups: Vec<(u32, u64, u32)> = Vec::new();
    for (molecule, at) in sorted {
        match groups.last_mut() {
            Some((m, a, copies)) if *m == molecule && *a == at => *copies += 1,
            _ => groups.push((molecule, at, 1)),
        }
    }
    report(
        "ext",
        &format!("step={step} base={} reads={reads}", base as char),
        &groups,
    );
}
