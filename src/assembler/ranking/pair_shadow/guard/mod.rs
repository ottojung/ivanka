use super::{rolling_canonical_kmers, HashSet};
use measure::measure;

/// A candidate must contain at least this fraction of each contig in a pair
/// before the pair is treated as displaced.
const PAIR_CONTAINMENT_PERCENT: usize = 75;
/// Two pair members are distinct haplotypes only below this mutual canonical
/// 31-mer containment. The historical guard used 95%; the pair-distinctness
/// experiment lowers the ceiling so alternative copies of one haplotype are
/// not mistaken for a displaced haplotype pair.
#[cfg(feature = "pair-distinctness-experiment")]
const PAIR_DISTINCT_PERCENT: usize = 75;
#[cfg(not(feature = "pair-distinctness-experiment"))]
const PAIR_DISTINCT_PERCENT: usize = 95;
/// Haplotype-scale contigs only; short shadows have their own rule.
const MINIMUM_CONTIG: usize = 500;
mod measure;

/// Shared measure for the guarded arm: use the union measure only when the
/// candidate contains a viable retained pair, otherwise the best single contig.
pub(crate) fn guard_shared(
    seq: &[u8],
    retained: &[Vec<u8>],
    valid: usize,
    union_shadow: bool,
) -> (usize, bool, bool) {
    let (union, per_max, pair) = guard_measure(seq, retained);
    let guarded = union_shadow && pair;
    let shared = if guarded { union } else { per_max };
    let longest = retained.iter().map(Vec::len).max().unwrap_or(0);
    let short = seq.len() * 4 <= longest * 3 && shared * 20 >= valid * 17;
    (shared, short, guarded)
}

/// A candidate that contains a viable pair of distinct retained contigs is a
/// composite of an existing haplotype pair, not a new haplotype. The length
/// test is a necessary consistency condition for real containment.
fn guard_measure(seq: &[u8], retained: &[Vec<u8>]) -> (usize, usize, bool) {
    let m = measure(seq, retained);
    let frac = |s: &HashSet<u64>| s.intersection(&m.unique).count() * 100 / s.len().max(1);
    let strong = (0..m.sets.len())
        .filter(|&i| {
            frac(&m.sets[i]) >= PAIR_CONTAINMENT_PERCENT
                && retained[i].len() >= MINIMUM_CONTIG
                && seq.len() >= retained[i].len()
        })
        .collect::<Vec<_>>();
    let pair = strong.iter().enumerate().any(|(x, &a)| {
        strong[x + 1..]
            .iter()
            .any(|&b| distinct(&m.sets[a], &m.sets[b]))
    });
    (m.union, m.per_max, pair)
}

/// Whether two retained contigs represent genuinely distinct haplotypes.
/// Near-identical alternative copies of one haplotype are not a displaced
/// pair even when together they cover a repeated path.
fn distinct(a: &HashSet<u64>, b: &HashSet<u64>) -> bool {
    let common = a.intersection(b).count();
    common * 100 < a.len() * PAIR_DISTINCT_PERCENT && common * 100 < b.len() * PAIR_DISTINCT_PERCENT
}

#[cfg(all(test, feature = "pair-distinctness-experiment"))]
mod tests;
