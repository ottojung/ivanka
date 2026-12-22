//! Estimate disjoint component abundance using uniquely assignable individual mates.
use super::{choice, placement::Index, Entry, Reads, Statistics, K};
use std::collections::HashSet;
mod classify;
mod counts;
mod emit;
#[cfg(feature = "umi-independent-assigned-denominator-experiment")]
mod molecule;
mod select;
mod threshold;
pub(super) use {emit::emit, select::choose};

pub(super) struct Selected {
    index: usize,
    repair_cycle: bool,
}

fn disjoint(a: &[u8], b: &[u8]) -> bool {
    let words: HashSet<_> = a.windows(K).collect();
    let other = crate::assembler::run::rc(b);
    let shared = |s: &[u8]| s.windows(K).filter(|w| words.contains(w)).count();
    (shared(b) + shared(&other)) * 20 <= b.len() - K + 1
}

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
        || !disjoint(sequence, &contigs[i])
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
    threshold::supplement(counts, masks.len(), placed, exact, repair_cycle).then_some(Selected {
        index: i,
        repair_cycle,
    })
}
