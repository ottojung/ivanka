mod breakpoints;
mod change;
mod enforce;
#[cfg(test)]
mod fixtures;
mod map;
mod pairs;
mod score;
mod split;
#[cfg(test)]
mod tests;

use super::{choose, rc, rolling_canonical_kmers, Reads};

/// Candidate filter for extension, recycle and fill consumers. Callers
/// recompute it after every contig mutation (see those call sites).
pub(in super::super) use enforce::retain;
/// Internal-junction split of grown composite contigs, including the
/// long main-cycle composites no short candidate can contain.
pub(in super::super) use enforce::split_list;
/// Placed original pairs, shared by phase statistics that judge a sequence.
pub(crate) use pairs::mapped as mapped_pairs;
