//! A long repeated primary can be one complete candidate plus a detour, for
//! example a walk that leaves one haplotype at a shared tract, goes once
//! around a second haplotype through its repeat and comes back. Breadth then
//! ranks the detour above the clean genome. When nearly every pair placing on
//! a shorter complete candidate also places on the primary, and the pairs
//! that only the primary explains are at most half as dense per base, the
//! candidate leads instead; later stages may still emit the detour's
//! haplotype as a contig of its own. Only read pairs and lengths decide.
use super::{evidence, Reads, Statistics, K};

pub(super) fn prefer(
    contigs: &[Vec<u8>],
    reads: &Reads,
    stats: &Statistics,
    primary: usize,
) -> usize {
    let length = contigs[primary].len();
    let eligible: Vec<_> = contigs
        .iter()
        .enumerate()
        .map(|(i, seq)| {
            i == primary
                || (seq.len() * 3 <= length * 2
                    && seq.len() * 5 >= length * 2
                    && stats.coverage[i] * 100 >= (seq.len() - K + 1) * 95)
        })
        .collect();
    if eligible.iter().filter(|&&e| e).count() < 2 {
        return primary;
    }
    let masks = evidence::masks(contigs, reads, &eligible, None);
    let lengths: Vec<_> = contigs.iter().map(Vec::len).collect();
    let best = choose(&masks, &eligible, &lengths, primary);
    if best != primary {
        eprintln!("IVANKA_PRIMARY_CONTAINED previous={primary} selected={best}");
    }
    best
}

pub(super) fn choose(masks: &[u16], eligible: &[bool], lengths: &[usize], primary: usize) -> usize {
    let p = 1u16 << primary;
    let base = masks.iter().filter(|&&m| m & p != 0).count();
    (0..eligible.len())
        .filter(|&i| i != primary && eligible[i])
        .filter_map(|i| {
            let b = 1u16 << i;
            let own = masks.iter().filter(|&&m| m & b != 0).count();
            let shared = masks.iter().filter(|&&m| m & b != 0 && m & p != 0).count();
            // Inside the primary, above the usual abundance floor, and the
            // rest of the primary at most half as densely supported.
            (own > 0
                && (own - shared) * 20 <= own
                && own * 100 >= masks.len() * 15
                && (base - shared) * lengths[i] * 2 <= own * (lengths[primary] - lengths[i]))
                .then_some((own, std::cmp::Reverse(i)))
        })
        .max()
        .map_or(primary, |(_, std::cmp::Reverse(i))| i)
}

#[cfg(test)]
mod tests;
