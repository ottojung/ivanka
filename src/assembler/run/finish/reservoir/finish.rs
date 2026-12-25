use super::{native_fragments, write_results, Reads};
/// Contigs written, and the model report's candidates when it is on.
type Finished = (usize, Option<Vec<Vec<u8>>>);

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
    mas: bool,
) -> Result<Finished, Box<dyn std::error::Error>> {
    native_fragments::retain_seeded(contigs, reads, max, seeds, protected, mas)?;
    // Second bounded pass catches composites grown by fragment extension
    // or residual appends after the pre-selection split. The reservoir
    // pool was prepared from already-split pieces, so it stays clean.
    native_fragments::phase_split(contigs, reads, protected, max);
    // The model report (docs/model-core.md, step 2) picks from the contigs
    // the writer starts from plus the reservoir pool.
    let candidates =
        crate::model::enabled().then(|| contigs.iter().chain(&pool).cloned().collect());
    let written = write_results::write(out, contigs, reads, max, standard, seeds, pool)?;
    Ok((written, candidates))
}
