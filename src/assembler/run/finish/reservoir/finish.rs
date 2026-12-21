use super::{native_fragments, write_results, Reads};
#[allow(clippy::too_many_arguments)]
pub(in super::super) fn finish(
    out: &str,
    contigs: &mut Vec<Vec<u8>>,
    reads: &Reads,
    max: usize,
    protected: usize,
    standard: bool,
    seeds: Option<&str>,
    pool: Vec<Vec<u8>>,
    phase_variants: Vec<Vec<u8>>,
    late_phase_variants: Vec<(Vec<u8>, usize)>,
    mas: bool,
) -> Result<usize, Box<dyn std::error::Error>> {
    native_fragments::retain_seeded(contigs, reads, max, seeds, protected, mas)?;
    // Second bounded pass catches composites grown by fragment extension
    // or residual appends after the pre-selection split. The reservoir
    // pool was prepared from already-split pieces, so it stays clean.
    native_fragments::phase_split(contigs, reads, protected, max);
    Ok(write_results::write(
        out,
        contigs,
        reads,
        max,
        standard,
        seeds,
        pool,
        phase_variants,
        late_phase_variants,
    )?)
}
