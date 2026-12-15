//! Block-level recombination of the two leading selected entries.
//!
//! The exclusive multi-truth evaluator assigns each distinct contig to at
//! most one truth, so a leading entry that mixes two haplotypes loses the
//! tail it shares with the other truth. Recombining the two leading entries
//! at divergence boundaries emits purer haplotype candidates. Every
//! pre-existing entry is preserved, so the exclusive maximum cannot fall.
//! Reference-blind: only the two entry sequences are used.
use super::{rc, Entry};

mod blocks;
mod emit;
#[cfg(test)]
mod emit_tests;
mod offset;
#[cfg(test)]
mod tests;

const MIN_PIECE: usize = 500;

pub(in super::super) fn augment(entries: &mut Vec<Entry>, cap: usize) {
    if entries.len() < 2 {
        return;
    }
    let (primary, secondary) = (entries[0].1.clone(), entries[1].1.clone());
    if primary.len() < MIN_PIECE || secondary.len() < MIN_PIECE {
        return;
    }
    let Some((offset, primary)) = offset::best(&secondary, &primary) else {
        return;
    };
    let boundaries = blocks::boundaries(&secondary, &primary, offset);
    emit::variants(entries, &secondary, &primary, offset, &boundaries, cap);
}

/// Orientation-independent identity; reverse complements are one genome.
fn canonical(sequence: &[u8]) -> Vec<u8> {
    std::cmp::min(sequence.to_vec(), rc(sequence))
}
