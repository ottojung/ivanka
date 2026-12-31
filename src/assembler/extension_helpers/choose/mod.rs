mod base;
mod consensus;
mod range;
mod thin;
pub(crate) use consensus::choose_extension_forked;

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
    choose_extension_forked(overhangs, min_cov, min_ratio, max_extension, false).0
}
