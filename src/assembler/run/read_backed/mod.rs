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

use super::{encode, mapped_pairs, rc, rolling_canonical_kmers, Reads, K};
use std::io;

type Entry = (String, Vec<u8>);

#[allow(clippy::too_many_arguments)]
pub(super) fn write(
    path: &str,
    contigs: &[Vec<u8>],
    reads: &Reads,
    max: usize,
    pool: Vec<Vec<u8>>,
    phase_variants: Vec<Vec<u8>>,
    late_phase_variants: Vec<(Vec<u8>, usize)>,
    lineage: &[usize],
) -> io::Result<usize> {
    if contigs.is_empty() {
        return output::write(path, &[]).map(|()| 0);
    }
    let hits = index::build(contigs);
    let statistics = scoring::count(contigs, reads, &hits);
    let chosen = ranking::best_with_pairs(contigs, reads, &statistics);
    let mut selected = output::select(chosen, &contigs[chosen], &statistics.depth[chosen], reads);
    let _novel = ranking::append_independent(&mut selected, contigs, reads, &statistics, chosen);
    output::report(contigs.len(), chosen, &statistics);
    drop(statistics);
    drop(hits);
    ranking::recover(&mut selected, pool, reads, max);
    // The dominant-path selection can keep one piece of an armed split and
    // discard its exact complement. Retain the complementary lineage of the
    // chosen contig, deduplicated and bounded by `max`.
    output::retain_siblings(&mut selected, contigs, lineage, chosen, max);
    // A selected contig may still join two read populations; splitting it
    // here keeps both phase paths instead of letting the dominant-path
    // selection discard the second one.
    output::split_phase(&mut selected, reads, max);
    ranking::split_collapsed(&mut selected, reads);
    #[cfg(feature = "residual-fragment-emission")]
    super::native_fragments::residual(&mut selected, reads, max);
    #[cfg(feature = "independent-fusion-split")]
    ranking::split_fusion(&mut selected, reads);
    output::append(&mut selected, phase_variants, max);
    output::append_late(&mut selected, late_phase_variants, max);
    output::finish(&mut selected, reads);
    output::augment(&mut selected, max, _novel);
    output::write(path, &selected)?;
    Ok(selected.len())
}
