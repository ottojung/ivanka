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
//! One amplified molecule yields hundreds of copies of one placement, while
//! an independent fragment yields one pair. A placement whose copy count
//! exceeds the shared cap is amplification-dominated and cannot vouch for
//! independent fragment support. This is a conservative admissibility filter,
//! not a proof of haplotype independence.

use super::walk::visit_positioned;
use super::{HashMap, K};

mod fragment;
mod insert;
mod position;
mod support;

use std::collections::HashSet;
pub(crate) use support::Coordinates;

/// Strand-invariant fragment support per sampled k-mer: one (molecule,
/// coordinate) entry per distinct pair placement, with placement copy counts
/// kept separately so amplification is visible without any truth.
pub(super) fn collect(seqs: &[Vec<u8>], molecules: &[u32]) -> Coordinates {
    let mut seen: HashMap<u64, HashSet<(u32, u64)>> = HashMap::new();
    let mut copies: HashMap<(u32, u64), u32> = HashMap::new();
    for (pair, chunk) in seqs.as_chunks::<4>().0.iter().take(50_000).enumerate() {
        // Geometry is undecidable without a mate overlap: coordinate
        // experiments drop the pair conservatively, while the signature
        // experiment does not need geometry at all.
        let Some(insert) = fragment::insert(&chunk[0], &chunk[2]) else {
            continue;
        };
        let molecule = fragment::molecule(molecules, pair, &chunk[0], &chunk[2]);
        let mut emitted = Vec::new();
        for read in [&chunk[0], &chunk[2]] {
            visit_positioned(read, |k, pos, _| {
                emitted.push((k, position::at(pos, insert)))
            });
        }
        emitted.sort_unstable();
        emitted.dedup();
        let mut placed = Vec::new();
        for (k, at) in emitted {
            seen.entry(k).or_default().insert((molecule, at));
            placed.push(at);
        }
        placed.sort_unstable();
        placed.dedup();
        for at in placed {
            *copies.entry((molecule, at)).or_insert(0) += 1;
        }
    }
    Coordinates::new(
        seen.into_iter()
            .map(|(k, support)| (k, support.into_iter().collect()))
            .collect(),
        copies,
    )
}

#[cfg(test)]
mod collect_tests;
#[cfg(all(test, feature = "fragment-signature-experiment"))]
mod signature_tests;
#[cfg(all(test, not(feature = "fragment-signature-experiment")))]
mod support_tests;
#[cfg(test)]
mod tests;
