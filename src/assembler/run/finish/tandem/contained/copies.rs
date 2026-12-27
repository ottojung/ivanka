//! Two contigs that share 85% of the 31-mers of one of them are taken for
//! two copies of one strain assembled with different switch points: two
//! strains that close differ at about one base in 190 or fewer (the true
//! strains of the synthetic and realistic cohorts share at most 47% and 84%).
//! The copy that explains fewer read pairs the other does not goes, one at a
//! time, so MiCall works on each strain once.
use super::rolling_canonical_kmers;
use std::collections::HashSet;

/// Least share, in twentieths, of a contig's 31-mers another contig must hold.
const TWENTIETHS: usize = 17;

/// Drop copies from `keep`; placement masks are asked for only when two
/// contigs are copies and none were computed yet.
pub(super) fn drop(
    seqs: &[&[u8]],
    masks: Option<Vec<u64>>,
    ask: impl FnOnce() -> Option<Vec<u64>>,
    keep: &mut [bool],
) {
    let c = copied(seqs);
    if c.iter().flatten().any(|&x| x) {
        if let Some(m) = masks.or_else(ask) {
            thin(&c, &m, keep);
        }
    }
}

/// For every pair, whether contig `i`'s 31-mers are 85% in contig `j`.
pub(super) fn copied(seqs: &[&[u8]]) -> Vec<Vec<bool>> {
    let words: Vec<HashSet<u64>> = seqs
        .iter()
        .map(|s| rolling_canonical_kmers(s).collect())
        .collect();
    let shared = |i: usize, j: usize| words[i].iter().filter(|k| words[j].contains(k)).count();
    let n = seqs.len();
    (0..n)
        .map(|i| {
            (0..n)
                .map(|j| j != i && shared(i, j) * 20 >= words[i].len() * TWENTIETHS)
                .collect()
        })
        .collect()
}

/// Drop the weaker of each copied pair until no kept pair is copied.
pub(super) fn thin(copied: &[Vec<bool>], masks: &[u64], keep: &mut [bool]) {
    let only = |i: usize, j: usize| masks.iter().filter(|&&m| m >> i & 1 > m >> j & 1).count();
    let n = keep.len();
    let beaten = |k: &[bool], i: usize| {
        (0..n).find(|&j| {
            k[i] && k[j] && (copied[i][j] || copied[j][i]) && (only(i, j), j) < (only(j, i), i)
        })
    };
    while let Some((i, j)) = (0..n)
        .filter_map(|i| beaten(keep, i).map(|j| (i, j)))
        .min_by_key(|&(i, j)| (only(i, j), std::cmp::Reverse(i)))
    {
        eprintln!("IVANKA_COPY_DROP contig={i} by={j}");
        keep[i] = false;
    }
}
