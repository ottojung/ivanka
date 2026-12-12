use super::{count_sampled_seed_kmers, sampled, visit};
use std::collections::{HashMap, HashSet};

/// One solid unit of seed evidence, matching the read-count solidity
/// threshold used by every downstream seed consumer.
const SOLID: u32 = 15;

/// Support is the larger of read observations and distinct molecules
/// (scaled by SOLID), over the same sampled pairs as ordinary counting.
/// Amplified copies of one molecule therefore never multiply molecule
/// support, while a singleton molecule vouches at the solid unit.
/// A pair emitting a k-mer through both mates still counts once.
pub(in super::super) fn collect(
    seqs: &[Vec<u8>],
    molecules: &[u32],
    audit: bool,
) -> HashMap<u64, u32> {
    let mut counts = HashMap::new();
    for read in sampled(seqs) {
        count_sampled_seed_kmers(read, &mut counts);
    }
    let mut by_molecule: HashMap<u64, HashSet<u32>> = HashMap::new();
    for (pair, chunk) in seqs.as_chunks::<4>().0.iter().take(50_000).enumerate() {
        let mut emitted = Vec::new();
        for read in [&chunk[0], &chunk[2]] {
            visit(read, |k| emitted.push(k));
        }
        emitted.sort_unstable();
        emitted.dedup();
        for k in emitted {
            by_molecule.entry(k).or_default().insert(molecules[pair]);
        }
    }
    // The strand experiment keeps support only when two molecules were
    // observed at distinct strand-invariant fragment coordinates, each at
    // most COPY_CAP copies, so one amplified molecule or a coordinate
    // collision cannot pose as independent fragment support.
    #[cfg(feature = "umi-multimolecule-strand-experiment")]
    let coordinates = super::strand::collect(seqs, molecules);
    // Copy counts are per placement, not per exact k-mer: sequencing errors
    // disperse one molecule's copies across k-mer variants, so only the
    // placement-level count measures amplification.
    for (key, count) in &mut counts {
        let distinct = by_molecule.get(key).map_or(0, HashSet::len) as u32;
        let reads = *count;
        *count = (*count).max(SOLID * distinct);
        #[cfg(feature = "umi-multimolecule-strand-experiment")]
        if !coordinates.admissible(*key) {
            #[cfg(feature = "umi-copy-trace")]
            super::strand::trace::trace(&coordinates, *key, reads);
            *count = 0;
        }
    }
    if !audit {
        counts.retain(|_, n| *n >= SOLID);
    }
    counts
}

#[cfg(all(
    test,
    feature = "umi-molecule-experiment",
    not(feature = "umi-multimolecule-strand-experiment")
))]
mod tests;
