use super::Coordinates;

/// Diagnostic mate-overlap decidability for one read pair. When no insert is
/// decidable the pair is dropped from seed coordinates, so the undecided
/// fraction is mechanism evidence rather than a cap effect.
#[cfg(feature = "umi-copy-trace")]
pub(crate) fn insert(first: usize, second: usize, decided: Option<usize>) {
    eprintln!(
        "INSERTTRACE first={first} second={second} decided={} insert={}",
        decided.is_some() as u8,
        decided.unwrap_or(0)
    );
}

/// Diagnostic full per-placement copy distribution, dumped once per arm from
/// the same sealed coordinate map every admissibility decision reads. It tests
/// whether the cap could bind anywhere, not only at already-rejected decisions.
#[cfg(feature = "umi-copy-trace")]
pub(crate) fn distribution(copies: &super::HashMap<(u32, u64), u32>) {
    let mut rows: Vec<_> = copies.iter().map(|(&(m, a), &c)| (m, a, c)).collect();
    rows.sort_unstable();
    let groups = rows
        .iter()
        .map(|(m, a, c)| format!("{m}:{a}:{c}"))
        .collect::<Vec<_>>()
        .join(",");
    eprintln!("COPYDIST entries={} groups={groups}", rows.len());
}
/// Diagnostic copy-support record for one rejected seed k-mer, including the
/// unadjusted read count so post hoc analysis can separate solid rejections
/// from low-count sequencing-error k-mers.
#[cfg(feature = "umi-copy-trace")]
pub(crate) fn trace(coordinates: &Coordinates, key: u64, reads: u32) {
    let Some(entries) = coordinates.support.get(&key) else {
        return;
    };
    let copies = |molecule: u32, at: u64| {
        coordinates
            .copies
            .get(&(molecule, at))
            .copied()
            .unwrap_or(0)
    };
    crate::assembler::extension_helpers::seed(key, reads, entries, copies);
}
