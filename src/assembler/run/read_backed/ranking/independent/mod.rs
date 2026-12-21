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
) -> (Vec<Vec<u8>>, Vec<Vec<u8>>) {
    let mut extras = Vec::new();
    if contigs.len() < 2 || contigs.len() > 16 || output.len() != 1 {
        return (Vec::new(), Vec::new());
    }
    let eligible = choice::eligible_paths(contigs, stats, primary);
    report::eligibility(contigs, stats, &eligible, primary);
    if eligible.iter().filter(|&&yes| yes).count() < 2 {
        return (Vec::new(), Vec::new());
    }
    let seq = &output[0].1;
    let masks = evidence::masks(contigs, reads, &eligible, Some((primary, seq)));
    report::support(&masks, &eligible, primary);
    choice::cover::augment_pair(output, contigs, &eligible, &masks, primary, &mut extras);
    if !choice::primary_supported(&masks, primary) {
        choice::replace(output, contigs, stats, &eligible, primary, &masks);
        return (
            choice::collect_novel(output, contigs, &eligible, primary, &masks),
            std::mem::take(&mut extras),
        );
    }
    let a = single::choose(contigs, reads, stats, &eligible, primary, seq, &masks);
    if a.is_empty() {
        return (
            choice::collect_novel(output, contigs, &eligible, primary, &masks),
            std::mem::take(&mut extras),
        );
    }
    single::emit(output, contigs, a, reads, stats);
    (Vec::new(), std::mem::take(&mut extras))
}
