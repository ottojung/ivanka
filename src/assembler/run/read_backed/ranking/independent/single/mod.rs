//! Estimate disjoint component abundance using uniquely assignable individual mates.
use super::{choice, placement::Index, Entry, Reads, Statistics, K};
mod classify;
mod counts;
mod emit;
#[cfg(feature = "umi-independent-assigned-denominator-experiment")]
mod molecule;
#[cfg(feature = "independent-pair-prefix-experiment")]
mod pair_prefix;
mod select;
#[cfg(test)]
mod tests;
mod threshold;
pub(super) use emit::emit;
pub(super) use select::choose;
pub(super) use select::Selected;

fn supplement(
    contigs: &[Vec<u8>],
    reads: &Reads,
    stats: &Statistics,
    eligible: &[bool],
    primary: usize,
    sequence: &[u8],
    masks: &[u16],
) -> Option<Selected> {
    let mut others = (0..eligible.len()).filter(|&i| i != primary && eligible[i]);
    let i = others.next()?;
    if others.next().is_some()
        || stats.coverage[i] * 100 < (contigs[i].len() - K + 1) * 95
        || !counts::disjoint(sequence, &contigs[i])
    {
        return None;
    }
    let placed = masks.iter().filter(|&&m| m != 0).count();
    let exact = masks.iter().filter(|&&m| m == 1 << i).count();
    #[cfg(not(feature = "umi-independent-placed-boundary-experiment"))]
    if exact < 100 || exact * 10 < placed {
        return None;
    }
    let counts = classify::classify(sequence, &contigs[i], reads, masks.len(), placed, exact, i);
    let repair_cycle = placed * 3 < masks.len() * 2;
    let selected = threshold::supplement(counts, masks.len(), placed, exact, repair_cycle);
    #[cfg(feature = "independent-pair-prefix-consumption-experiment")]
    let selected = pair_prefix::consume::selected(i, &Index::new(&contigs[i]), reads, selected);
    selected.then_some(Selected {
        index: i,
        repair_cycle,
    })
}
