//! A path that walks once around the genome and on past its own start (the
//! terminal repeat that joins both ends of HIV makes the graph a cycle) is one
//! genome long, whatever its raw length. The stretch past the start may come
//! from another strain, so it is found by words shared at one offset rather
//! than by an exact repeat. The rescue measures every path cut where its
//! read-on stops repeating its own start, so neither strain carries the
//! other's end, and a complete genome keeps both copies of its repeat.

use super::{masks, Reads};
use std::collections::HashMap;

const WORD: usize = 15;
const HEAD: usize = 1000;
const MIN_PERIOD: usize = 2500;
const BAND: usize = 100;
/// Words of the first `HEAD` bases that must recur at one offset.
const MIN_SHARED: usize = 200;

pub(super) fn span(seq: &[u8]) -> usize {
    let mut at: HashMap<&[u8], Vec<usize>> = HashMap::new();
    for j in MIN_PERIOD..(seq.len() + 1).saturating_sub(WORD) {
        at.entry(&seq[j..j + WORD]).or_default().push(j);
    }
    let mut offsets: HashMap<usize, usize> = HashMap::new();
    for i in 0..HEAD.min((seq.len() + 1).saturating_sub(WORD)) {
        for &j in at.get(&seq[i..i + WORD]).into_iter().flatten().take(4) {
            *offsets.entry(j - i).or_default() += 1;
        }
    }
    let mut bands: HashMap<usize, usize> = HashMap::new();
    for (&d, &n) in &offsets {
        *bands.entry(d / BAND).or_default() += n;
    }
    let Some((band, _)) = bands
        .into_iter()
        .filter(|&(_, n)| n >= MIN_SHARED)
        .max_by_key(|&(band, n)| (n, std::cmp::Reverse(band)))
    else {
        return seq.len();
    };
    let period = (band * BAND..(band + 1) * BAND)
        .max_by_key(|d| (offsets.get(d).copied().unwrap_or(0), std::cmp::Reverse(*d)))
        .unwrap_or(band * BAND);
    // Two homologous strains side by side read on by a whole genome.
    if period >= seq.len() || (seq.len() - period) * 2 > period {
        return seq.len();
    }
    period + repeat::matching(&seq[period..], seq, BAND)
}

/// Every path cut to one cycle, with its pair evidence, or `None` when no
/// path walks past its start (the evidence is then unchanged).
pub(super) fn cut(
    seqs: &[Vec<u8>],
    reads: &Reads,
    eligible: &[bool],
) -> Option<(Vec<Vec<u8>>, Vec<u16>)> {
    let cut = cycles(seqs)?;
    let pairs = masks(&cut, reads, eligible, None);
    Some((cut, pairs))
}

mod repeat;
use repeat::cycles;
#[cfg(test)]
mod tests;
