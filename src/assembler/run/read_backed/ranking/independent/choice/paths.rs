use super::{Statistics, K};

// A non-primary path needs read-covered breadth to count as an independent
// witness; the primary is always eligible so its own evidence is reported.
pub(in super::super) fn eligible_paths(
    contigs: &[Vec<u8>],
    stats: &Statistics,
    primary: usize,
) -> Vec<bool> {
    let breadth = |i: usize| {
        contigs[i].len() >= 500 && stats.coverage[i] * 5 >= (contigs[i].len() - K + 1) * 4
    };
    (0..contigs.len())
        .map(|i| i == primary || breadth(i))
        .collect()
}

// Require distinct pair support for the already emitted sequence, too.
pub(in super::super) fn primary_supported(masks: &[u16], primary: usize) -> bool {
    if masks.is_empty() {
        return false;
    }
    let exact = masks.iter().filter(|&&m| m == 1 << primary).count();
    #[cfg(feature = "umi-independent-assigned-denominator-experiment")]
    let denominator = masks.iter().filter(|&&m| m != 0).count().max(1);
    #[cfg(not(feature = "umi-independent-assigned-denominator-experiment"))]
    let denominator = masks.len();
    exact * 100 >= denominator * 15
}

#[cfg(test)]
mod tests;
