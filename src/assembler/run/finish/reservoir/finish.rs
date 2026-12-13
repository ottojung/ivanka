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
    mut lineage: Vec<usize>,
) -> Result<usize, Box<dyn std::error::Error>> {
    // Residual and rescue appends happened after selection: each new contig
    // starts its own group.
    let added = contigs.len().saturating_sub(lineage.len());
    super::super::lineage::extend(&mut lineage, added);
    let originals = contigs.clone();
    native_fragments::retain_seeded(contigs, reads, max, seeds, protected, mas)?;
    // Seeded retention can drop, replace or refill contigs after the
    // selection: remap the lineage by exact sequence before the final split.
    let lineage = super::super::lineage::remap(&originals, contigs, &lineage);
    // Second bounded pass catches composites grown by fragment extension
    // or residual appends after the pre-selection split. The reservoir
    // pool was prepared from already-split pieces, so it stays clean.
    let split = native_fragments::phase_split(contigs, reads, protected, max);
    let lineage = super::super::lineage::compose(&lineage, &split);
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
        &lineage,
    )?)
}
