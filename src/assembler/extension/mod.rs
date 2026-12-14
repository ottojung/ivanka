pub(super) use super::extension_helpers::record_extension_support;
use super::extension_helpers::{
    choose_extension_forked as choose_with_fork, cycle_cut_keeps_prior_path, summarize,
    CycleTracker, Fork,
};
use super::reads::{encode, rc, Reads, K, MAX_CONTIG_LENGTH, MAX_EXTENSION};
use std::collections::HashSet;
mod branch;
mod grow;
mod path;
mod phase;
mod probe;
mod round;
#[cfg(test)]
mod test_fork;
#[cfg(test)]
mod test_fork_library;
mod update;
pub(super) use grow::extend_forked;

/// Grow a contig from the same paired reads until coverage, length, or cycle
/// constraints stop it. Supporting-read IDs are deduplicated across extension
/// rounds; they are not evidence of independent molecules.
pub(super) fn extend(
    seq: Vec<u8>,
    reads: &Reads,
    min_cov: usize,
    min_ratio: usize,
) -> (Vec<u8>, usize) {
    let done = extend_forked(seq, reads, min_cov, min_ratio);
    (done.seq, done.support)
}
