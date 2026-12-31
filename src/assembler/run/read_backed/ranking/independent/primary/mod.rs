//! Experiment: corroborate a long, repeated primary with complete mate placements.
use super::{evidence, Reads, Statistics, K};
#[path = "primary_choice.rs"]
mod choice;
mod contained;
#[cfg(test)]
use choice::choose;
mod decision;
mod discordant;
mod limits;
#[cfg(test)]
use limits::repeated;

pub(in super::super::super) fn prefer(
    contigs: &[Vec<u8>],
    reads: &Reads,
    stats: &Statistics,
    primary: usize,
) -> usize {
    if contigs.len() < 2 || contigs.len() > 16 || contigs[primary].len() < 2500 {
        return primary;
    }
    let length = contigs[primary].len();
    let eligible: Vec<_> = contigs
        .iter()
        .enumerate()
        .map(|(i, seq)| i == primary || limits::eligible(seq.len(), length, stats.coverage[i]))
        .collect();
    if limits::repeated(&contigs[primary]) && eligible.iter().filter(|&&e| e).count() > 1 {
        let masks = evidence::masks(contigs, reads, &eligible, None);
        let best = decision::select(contigs, &masks, &eligible, primary);
        if best != primary {
            eprintln!("IVANKA_PRIMARY_COMPLETE_PAIR previous={primary} selected={best}");
            return best;
        }
    }
    contained::prefer(contigs, reads, stats, primary)
}

#[cfg(test)]
#[path = "primary_tests.rs"]
mod tests;
