//! Original-pair evidence selects a defensible dominant contig without references.
mod circle;
mod index;
mod island;
mod output;
mod ranking;
mod scoring;
#[cfg(test)]
mod tests;
mod tiling;
mod trimming;

#[cfg(feature = "final-union-consolidation-experiment")]
use super::fasta_seeds;
use super::{encode, rc, rolling_canonical_kmers, Reads, K};
use std::io;

type Entry = (String, Vec<u8>);

pub(super) fn write(
    path: &str,
    contigs: &[Vec<u8>],
    reads: &Reads,
    max: usize,
    pool: Vec<Vec<u8>>,
    phase_variants: Vec<Vec<u8>>,
    late_phase_variants: Vec<(Vec<u8>, usize)>,
    seeds: Option<&str>,
) -> io::Result<usize> {
    if contigs.is_empty() {
        return output::write(path, &mut Vec::new(), seeds).map(|()| 0);
    }
    let hits = index::build(contigs);
    let statistics = scoring::count(contigs, reads, &hits);
    let chosen = ranking::best_with_pairs(contigs, reads, &statistics);
    let mut selected = output::select(chosen, &contigs[chosen], &statistics.depth[chosen], reads);
    ranking::append_independent(&mut selected, contigs, reads, &statistics, chosen);
    output::report(contigs.len(), chosen, &statistics);
    drop(statistics);
    drop(hits);
    ranking::recover(&mut selected, pool, reads, max);
    ranking::split_collapsed(&mut selected, reads);
    #[cfg(feature = "residual-fragment-emission")]
    super::native_fragments::residual(&mut selected, reads, max);
    #[cfg(feature = "independent-fusion-split")]
    ranking::split_fusion(&mut selected, reads);
    output::append(&mut selected, phase_variants, max);
    let late = late_phase_variants.into_iter().map(|(s, _)| s).collect();
    output::append_late(&mut selected, late, max);
    output::trim_repeat(&mut selected);
    output::write(path, &mut selected, seeds)?;
    Ok(selected.len())
}
