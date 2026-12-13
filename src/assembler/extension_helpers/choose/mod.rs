mod consensus;
mod fork;
#[cfg(feature = "umi-molecule-experiment")]
pub(super) mod molecule;
pub(crate) use consensus::choose_extension_forked;

/// Use molecule-aware admissibility only when paired molecule ids are
/// available for every overhang; otherwise the ordinary consensus exactly.
pub(crate) fn choose_with_molecules(
    overhangs: &[impl AsRef<[u8]>],
    molecules: &[u32],
    min_cov: usize,
    min_ratio: usize,
    max_extension: usize,
) -> (Vec<u8>, Option<Fork>) {
    #[cfg(feature = "umi-molecule-majority-trace")]
    eprintln!(
        "choose-with-molecules overhangs={} molecules={}",
        overhangs.len(),
        molecules.len()
    );
    #[cfg(feature = "umi-molecule-experiment")]
    if !molecules.is_empty() && molecules.len() == overhangs.len() {
        return molecule::choose_extension_molecules(
            overhangs,
            molecules,
            min_cov,
            min_ratio,
            max_extension,
        );
    }
    let _ = molecules;
    choose_extension_forked(overhangs, min_cov, min_ratio, max_extension)
}

/// A credible second allele seen while choosing one consensus extension.
pub(crate) struct Fork {
    pub(crate) at: usize,
    pub(crate) base: u8,
    pub(crate) support: usize,
}

#[cfg(test)]
pub(crate) fn choose_extension(
    overhangs: &[impl AsRef<[u8]>],
    min_cov: usize,
    min_ratio: usize,
    max_extension: usize,
) -> Vec<u8> {
    choose_extension_forked(overhangs, min_cov, min_ratio, max_extension).0
}
