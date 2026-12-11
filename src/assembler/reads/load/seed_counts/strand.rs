//! Strand-invariant fragment coordinates for seed evidence.
//!
//! A read pair observes a fragment through two mates, and a strand flip swaps
//! which mate is forward. The physical position of a k-mer inside its
//! fragment is therefore seen either at offset `o` (forward mate) or at
//! `insert - K - o` (reverse mate). Both map to `min(o, insert - K - o)`,
//! which is invariant under the swap and needs no reference. The insert is
//! estimated from the mate overlap alone, because the reverse complement of
//! the second mate is a forward-strand copy of the fragment's right end.
//!
//! One amplified molecule yields hundreds of copies of one coordinate, while
//! an independent fragment yields one pair. A placement whose copy count
//! exceeds the shared cap is amplification-dominated and cannot vouch for
//! independent fragment support. This is a conservative admissibility filter,
//! not a proof of haplotype independence.

use super::walk::visit_positioned;
use super::{HashMap, K};

mod insert;
mod position;
mod support;

use insert::insert;
use position::coordinate;
pub(super) use support::admissible;

/// Fragment-coordinate support per sampled k-mer: (molecule, coordinate,
/// copies). Copies counts pairs of one molecule at one coordinate, so
/// amplification is visible without any truth.
pub(super) fn collect(seqs: &[Vec<u8>], molecules: &[u32]) -> HashMap<u64, Vec<(u32, u64, u32)>> {
    let mut seen: HashMap<u64, HashMap<(u32, u64), u32>> = HashMap::new();
    for (pair, chunk) in seqs.as_chunks::<4>().0.iter().take(50_000).enumerate() {
        let insert = insert(&chunk[0], &chunk[2]);
        let molecule = molecules[pair];
        let mut emitted = Vec::new();
        for (mate, read) in [(0u64, &chunk[0]), (1u64, &chunk[2])] {
            visit_positioned(read, |k, pos, _| {
                emitted.push((k, coordinate(mate, pos, insert)));
            });
        }
        emitted.sort_unstable();
        emitted.dedup();
        for (k, at) in emitted {
            *seen
                .entry(k)
                .or_default()
                .entry((molecule, at))
                .or_insert(0) += 1;
        }
    }
    seen.into_iter()
        .map(|(k, support)| {
            (
                k,
                support.into_iter().map(|((m, at), n)| (m, at, n)).collect(),
            )
        })
        .collect()
}

#[cfg(test)]
mod collect_tests;
#[cfg(test)]
mod tests;
