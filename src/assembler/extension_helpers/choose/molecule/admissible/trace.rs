use super::admissible;

/// [`admissible`] with an optional diagnostic trace on rejection. It keeps
/// the extension call site one expression and never changes the decision.
pub(crate) fn admissible_traced(
    placements: &mut [(u32, u64)],
    step: usize,
    base: u8,
    reads: usize,
) -> bool {
    let accepted = admissible(placements);
    #[cfg(feature = "umi-copy-trace")]
    if !accepted {
        crate::assembler::extension_helpers::extension(step, base, reads, placements);
    }
    #[cfg(not(feature = "umi-copy-trace"))]
    let _ = (step, base, reads);
    accepted
}
