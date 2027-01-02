//! Read-observed gap bridging.
//!
//! One original read can carry the right end of one written contig, the
//! bases after it, and the left start of another written contig. Those
//! intervening bases are then observed, not inferred: the read sequence
//! itself contains the gap. The joined sequence is appended as a new contig
//! and every original is kept. This is not a mate-pair join (which only
//! proves adjacency and concatenates existing contigs) and not a mosaic
//! exchange (which recombines two existing contigs without new bases).
//! Reference-blind: only Ivanka's own contigs and the original reads are
//! consulted.
#[cfg(feature = "gap-bridge-experiment")]
mod file;
#[cfg(feature = "gap-bridge-experiment")]
mod propose;
#[cfg(feature = "gap-bridge-experiment")]
mod repeat;
#[cfg(feature = "gap-bridge-experiment")]
mod run;
#[cfg(feature = "gap-bridge-experiment")]
mod scan;
#[cfg(feature = "gap-bridge-experiment")]
mod tally;
#[cfg(all(test, feature = "gap-bridge-experiment"))]
mod tests;
#[cfg(all(test, feature = "gap-bridge-experiment"))]
mod tests_orientation;
#[cfg(all(test, feature = "gap-bridge-experiment"))]
mod tests_represented;

use super::Reads;
#[cfg(feature = "gap-bridge-experiment")]
use super::{encode, rc, rolling_canonical_kmers, K};
#[cfg(feature = "gap-bridge-experiment")]
pub(super) use run::run;
#[cfg(not(feature = "gap-bridge-experiment"))]
pub(super) fn run(_: &str, written: usize, _: &Reads, _: usize) -> std::io::Result<usize> {
    Ok(written)
}

/// At least this many distinct original reads must observe the same gap.
#[cfg(feature = "gap-bridge-experiment")]
const MIN_SUPPORT: usize = 5;
/// At most this many bridges are appended.
#[cfg(feature = "gap-bridge-experiment")]
const MAX_BRIDGES: usize = 2;
