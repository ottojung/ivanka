//! Recover only independently witnessed terminal chunks after cycle reopening.
use super::{rc, Reads};
use std::collections::HashMap;
const ANCHOR: usize = 64;
use super::CHUNK;

pub(super) fn next(sequence: &[u8], reads: &Reads) -> Option<[u8; CHUNK]> {
    let anchor = sequence.get(sequence.len().checked_sub(ANCHOR)?..)?;
    let reversed = rc(anchor);
    if sequence
        .windows(ANCHOR)
        .filter(|w| *w == anchor || *w == reversed)
        .count()
        != 1
    {
        return None;
    }
    let (tails, ids) = reads.overhangs_with_ids(sequence);
    let mut pairs = HashMap::new();
    let mut partials = Vec::new();
    for (tail, id) in tails.iter().zip(ids) {
        let read = reads.seqs.get(id as usize * 2)?;
        if read.len().saturating_sub(tail.len()) < ANCHOR {
            continue;
        }
        if tail.len() < CHUNK {
            partials.push(tail.as_slice());
            continue;
        }
        let chunk: [u8; CHUNK] = tail[..CHUNK].try_into().ok()?;
        if !chunk.iter().all(|b| b"ACGT".contains(b)) {
            continue;
        }
        let p = reads.seqs.pair(id as usize / 2)?;
        let key = (p[0], p[2]).min((p[3], p[1]));
        pairs
            .entry(key)
            .and_modify(|v| {
                if *v != Some(chunk) {
                    *v = None
                }
            })
            .or_insert(Some(chunk));
    }
    let first = pairs.values().next().copied().flatten()?;
    (pairs.len() >= 3
        && pairs.values().all(|v| *v == Some(first))
        && partials.iter().all(|p| first.starts_with(p)))
    .then_some(first)
}
