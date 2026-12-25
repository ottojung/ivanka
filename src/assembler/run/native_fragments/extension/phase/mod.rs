mod breakpoints;
mod change;
mod enforce;
mod group;
mod map;
mod pairs;
mod score;
mod split;
#[cfg(test)]
mod tests;

use super::{choose, rc, rolling_canonical_kmers, FastMap, Reads};

/// Candidate filter for extension, recycle and fill consumers. Callers
/// recompute it after every contig mutation (see those call sites).
pub(in super::super) use enforce::retain;
use std::sync::atomic::{AtomicBool, Ordering};

static SPLIT: AtomicBool = AtomicBool::new(false);

/// Turn the composite split on (the `--phase-split` experiment). Off by
/// default: on equal_strains-s001 it cut a composite at a real self-wrap
/// junction but missed the strain switch the statistic cannot see, and the
/// piece it wrote mixed the two strains.
pub(crate) fn enable_split() {
    SPLIT.store(true, Ordering::Relaxed);
}

/// Internal-junction split of grown composite contigs, including the
/// long main-cycle composites no short candidate can contain.
pub(in super::super) fn split_list(
    contigs: &mut Vec<Vec<u8>>,
    counts: Option<&mut Vec<usize>>,
    reads: &Reads,
    protected: usize,
    limit: usize,
) {
    if SPLIT.load(Ordering::Relaxed) {
        enforce::split_list(contigs, counts, reads, protected, limit);
    }
}
