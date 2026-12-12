//! Grow post-processed entries once more with the ordinary read-backed walk.
//!
//! Splitting, island clipping and repeat trimming run after the last
//! extension, so a selected entry can end inside sequence that its own
//! original pairs still cover. Completing such an entry offers the
//! exclusive evaluator a haplotype it could not otherwise assign, while
//! the ordinary entry stays byte-identical.
use super::{rc, Entry, Reads};
#[cfg(test)]
mod tests;

/// Added bases that indicate a clipped end rather than a few stray bases.
const MIN_GAIN: usize = 64;
/// Fragments shorter than this are not genomes with a clipped end.
const MIN_ENTRY: usize = 1000;
/// Keep the completed family small so ordinary output keeps its place.
const MAX_VARIANTS: usize = 2;

pub(in super::super) fn entries(
    entries: &mut Vec<Entry>,
    reads: &Reads,
    cap: usize,
    extend: impl Fn(Vec<u8>, &Reads, usize, usize) -> (Vec<u8>, usize),
) {
    let originals = entries.clone();
    let mut added = 0;
    for (_, sequence) in originals {
        if added == MAX_VARIANTS || entries.len() >= cap {
            break;
        }
        if sequence.len() < MIN_ENTRY {
            continue;
        }
        let (grown, _support) = extend(sequence.clone(), reads, 6, 2);
        if grown.len() < sequence.len() + MIN_GAIN {
            continue;
        }
        if entries
            .iter()
            .any(|(_, other)| same_molecule(other, &grown))
        {
            continue;
        }
        eprintln!(
            "IVANKA_TERMINAL_COMPLETION from={} to={}",
            sequence.len(),
            grown.len()
        );
        entries.push((format!(">ivanka_completed len={}", grown.len()), grown));
        added += 1;
    }
}

fn same_molecule(a: &[u8], b: &[u8]) -> bool {
    a == b || a == rc(b)
}
