//! Retain independently witnessed paths without inferring shared genome membership.
mod choice;
mod evidence;
#[cfg(test)]
mod identity_tests;
mod placement;
mod primary;
mod single;
pub(super) mod split;
pub(in super::super) use {evidence::*, primary::prefer};
mod report;
#[cfg(test)]
mod tests;
use super::{encode, Entry, Reads, Statistics, K};

pub(in super::super) fn append(
    output: &mut Vec<Entry>,
    contigs: &[Vec<u8>],
    reads: &Reads,
    stats: &Statistics,
    primary: usize,
) -> Vec<Vec<u8>> {
    if contigs.len() < 2 || contigs.len() > 16 || output.len() != 1 {
        return Vec::new();
    }
    let eligible = choice::eligible_paths(contigs, stats, primary);
    report::eligibility(contigs, stats, &eligible, primary);
    if eligible.iter().filter(|&&yes| yes).count() < 2 {
        return Vec::new();
    }
    let masks = evidence::masks(contigs, reads, &eligible, Some((primary, &output[0].1)));
    report::support(&masks, &eligible, primary);
    if !choice::primary_supported(&masks, primary) {
        choice::replace(output, contigs, stats, &eligible, primary, &masks);
        #[cfg(feature = "novel-path-append-experiment")]
        return choice::collect_novel(output, contigs, &eligible, primary, &masks);
        #[cfg(not(feature = "novel-path-append-experiment"))]
        return Vec::new();
    }
    let additional = single::choose(
        contigs,
        reads,
        stats,
        &eligible,
        primary,
        &output[0].1,
        &masks,
    );
    single::emit(output, contigs, additional, reads, stats);
    Vec::new()
}
