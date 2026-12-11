mod matched;
#[cfg(feature = "umi-molecule-experiment")]
mod molecules;
mod statistics;
use super::{index::Hits, Reads, K};
pub(crate) use matched::matched;
pub(crate) use statistics::Statistics;

/// Count each original read pair once per contig, irrespective of hit count.
pub(super) fn count(contigs: &[Vec<u8>], reads: &Reads, hits: &Hits) -> Statistics {
    let mut depth = contigs
        .iter()
        .map(|seq| vec![0; seq.len().saturating_sub(K - 1)])
        .collect::<Vec<_>>();
    let mut pairs = vec![0usize; contigs.len()];
    for oriented in reads.seqs.chunks_exact(4).take(80_000) {
        for (candidate, loci) in matched(hits, oriented) {
            if loci.len() < 2 {
                continue;
            }
            pairs[candidate] += 1;
            for locus in loci {
                depth[candidate][locus] += 1;
            }
        }
    }
    #[allow(unused_mut)]
    let mut statistics = Statistics::new(depth, pairs);
    #[cfg(feature = "umi-molecule-experiment")]
    molecules::promote(&mut statistics, contigs, reads, hits);
    statistics
}
