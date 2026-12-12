use super::Coordinates;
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
