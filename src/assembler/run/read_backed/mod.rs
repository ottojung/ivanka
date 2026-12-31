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

use super::{encode, rc, rolling_canonical_kmers, rolling_codes, FastMap, KmerCounts, Reads, K};
#[cfg(feature = "closed-cycle-linearization-experiment")]
pub(crate) use circle::linearize;

type Entry = (String, Vec<u8>);

pub(super) fn write(
    path: &str,
    contigs: &[Vec<u8>],
    reads: &Reads,
    max: usize,
    pool: Vec<Vec<u8>>,
) -> std::io::Result<usize> {
    if contigs.is_empty() {
        return output::write(path, &[]).map(|()| 0);
    }
    let hits = index::build(contigs);
    let statistics = scoring::count(contigs, reads, &hits);
    let chosen = ranking::best_with_pairs(contigs, reads, &statistics);
    let mut selected = output::select(chosen, &contigs[chosen], &statistics.depth[chosen], reads);
    let _novel = ranking::append_independent(&mut selected, contigs, reads, &statistics, chosen);
    output::report(contigs.len(), chosen, &statistics);
    drop((statistics, hits));
    let candidates: Vec<Vec<u8>> = contigs.iter().chain(&pool).cloned().collect();
    ranking::recover(&mut selected, pool, reads);
    ranking::split_collapsed(&mut selected, reads);
    ranking::join::extend(&mut selected, &candidates, reads);
    #[cfg(feature = "independent-fusion-split")]
    ranking::split_fusion(&mut selected, reads);
    output::finish(&mut selected, reads);
    output::augment(&mut selected, max, _novel);
    output::write(path, &selected)?;
    Ok(selected.len())
}

/// One placement mask per distinct original pair (bit `i`: placed exactly
/// on contig `i`), or `None` past the 64 contigs one mask holds.
pub(super) fn placed_masks(contigs: &[&[u8]], reads: &Reads) -> Option<Vec<u64>> {
    (contigs.len() <= 64).then(|| ranking::wide_masks(contigs, reads, &vec![true; contigs.len()]))
}
