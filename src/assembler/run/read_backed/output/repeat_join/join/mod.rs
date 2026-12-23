//! Join collinear overlapping pieces of one haplotype.
//!
//! Two written contigs can be pieces of the same genome: each extends the
//! other on one side and they agree over a long interval. A shared repeat
//! looks the same by overlap alone, so a join also needs phase witnesses -
//! other written contigs that disagree with the overlap at several bases.
//! Reference-blind: only Ivanka's own contigs are consulted.

use super::Entry;

mod diagonal;
mod duplicate;
mod merge;
mod overlap;
mod pair;
pub(super) use super::rc;
#[cfg(test)]
mod helpers;
mod seed;
#[cfg(test)]
mod tests;
mod witness;

/// A join needs this much near-identical overlap.
const MIN_OVERLAP: usize = 1000;
/// Minimum exact-base identity over the overlap, in percent.
const MIN_IDENTITY_PCT: usize = 99;
/// Positions where another contig disagrees with the overlap.
const MIN_WITNESS: usize = 5;
/// Exact seed length for diagonal anchoring.
const K: usize = 31;
/// A join must extend the longer piece by at least this much.
const MIN_EXTENSION: usize = 200;
/// At most this many joined contigs are appended.
const MAX_JOINS: usize = 2;

pub(crate) fn join_collinear(entries: &mut Vec<Entry>, max: usize) {
    let originals = entries.len();
    let mut joined: Vec<Entry> = Vec::new();
    'pairs: for i in 0..originals {
        for j in i + 1..originals {
            if joined.len() == MAX_JOINS || entries.len() + joined.len() >= max {
                break 'pairs;
            }
            let others: Vec<&[u8]> = entries
                .iter()
                .enumerate()
                .filter(|(k, _)| *k != i && *k != j)
                .map(|(_, e)| e.1.as_slice())
                .collect();
            if let Some(seq) = pair::candidate(&entries[i].1, &entries[j].1, &others) {
                joined.push((format!(">ivanka_join len={}", seq.len()), seq));
            }
        }
    }
    entries.extend(joined);
}
