//! Retain independently witnessed paths without inferring shared genome membership.
mod choice;
mod evidence;
#[cfg(test)]
mod identity_tests;
mod placement;
mod primary;
mod single;
pub(in super::super) use primary::prefer;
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
) {
    if contigs.len() < 2 || contigs.len() > 16 || output.len() != 1 {
        return;
    }
    let eligible = evidence::eligible(contigs, stats, primary);
    report::eligibility(contigs, stats, &eligible, primary);
    if eligible.iter().filter(|&&yes| yes).count() < 2 {
        return;
    }
    let masks = evidence::masks(contigs, reads, &eligible, Some((primary, &output[0].1)));
    report::support(&masks, &eligible, primary);
    let supported = choice::primary_supported(&masks, primary);
    if supported {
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
    }
    if output.len() == 1 {
        choice::replace(
            output, contigs, stats, &eligible, primary, &masks, !supported,
        );
    }
}
