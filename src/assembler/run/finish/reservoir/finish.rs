use super::{native_fragments, write_results, Reads};
#[allow(clippy::too_many_arguments)]
pub(in super::super) fn finish(
    out: &str,
    contigs: &mut Vec<Vec<u8>>,
    reads: &Reads,
    max: usize,
    retain_max: usize,
    protected: usize,
    standard: bool,
    seeds: Option<&str>,
    pool: Vec<Vec<u8>>,
    phase_variants: Vec<Vec<u8>>,
    late_phase_variants: Vec<(Vec<u8>, usize)>,
    mas: bool,
) -> Result<usize, Box<dyn std::error::Error>> {
    native_fragments::retain_seeded(contigs, reads, retain_max, seeds, protected, mas)?;
    #[cfg(feature = "residual-fragment-seeded-emission")]
    if seeds.is_some() {
        native_fragments::residual_sequences(contigs, reads, max);
    }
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
