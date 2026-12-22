use super::{index::Hits, rolling_codes, Reads, K};

pub(super) struct Statistics {
    pub(super) depth: Vec<Vec<u32>>,
    pub(super) pairs: Vec<usize>,
    pub(super) coverage: Vec<usize>,
}

/// Count each original read pair once per contig, irrespective of hit count.
pub(super) fn count(contigs: &[Vec<u8>], reads: &Reads, hits: &Hits) -> Statistics {
    let mut depth = contigs
        .iter()
        .map(|seq| vec![0; seq.len().saturating_sub(K - 1)])
        .collect::<Vec<_>>();
    let mut pairs = vec![0usize; contigs.len()];
    // One reusable locus list per contig instead of a fresh map and set for
    // every read pair; sorting and deduplicating keeps the distinct-locus
    // semantics of the set without hashing.
    let mut matched = vec![Vec::<usize>::new(); contigs.len()];
    for oriented in reads.seqs.chunks_exact(4).take(80_000) {
        for loci in &mut matched {
            loci.clear();
        }
        for read in [&oriented[0], &oriented[2]] {
            if read.len() < K {
                continue;
            }
            // The historical scan samples every second read position.
            for (_, code) in rolling_codes(read).filter(|(pos, _)| pos.is_multiple_of(2)) {
                if let Some(locations) = hits.get(&code) {
                    for &(candidate, locus) in locations {
                        matched[candidate].push(locus);
                    }
                }
            }
        }
        for (candidate, loci) in matched.iter_mut().enumerate() {
            loci.sort_unstable();
            loci.dedup();
            if loci.len() >= 2 {
                pairs[candidate] += 1;
                for &locus in loci.iter() {
                    depth[candidate][locus] += 1;
                }
            }
        }
    }
    let coverage = depth
        .iter()
        .map(|d| d.iter().filter(|&&v| v >= 3).count())
        .collect();
    Statistics {
        depth,
        pairs,
        coverage,
    }
}
