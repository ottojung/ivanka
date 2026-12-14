#[cfg(any(feature = "u-shadow-experiment", feature = "guard-u-experiment"))]
use super::rolling_canonical_kmers;
#[cfg(feature = "guard-u-experiment")]
use super::HashSet;
#[cfg(feature = "u-shadow-experiment")]
use super::{HashMap, K};
#[cfg(feature = "u-shadow-experiment")]
use cover::Cover;
#[cfg(feature = "u-shadow-experiment")]
mod cover;
#[cfg(feature = "guard-u-experiment")]
mod guard;
#[cfg(feature = "guard-u-experiment")]
pub(super) use guard::guard_shared;

// Original read pairs explained by a candidate but not by any retained contig:
// both mates occur in the candidate and at least one mate occurs nowhere in
// the retained set. Zero means the candidate is a pure union shadow. The
// decision is compiled out unless the experimental feature is enabled.
pub(crate) fn unexplained(
    redundant: bool,
    union_shadow: bool,
    seq: &[u8],
    retained: &[Vec<u8>],
    read_seqs: Option<&[Vec<u8>]>,
) -> usize {
    #[cfg(not(feature = "u-shadow-experiment"))]
    let _ = (redundant, union_shadow, seq, retained, read_seqs);
    #[cfg(feature = "u-shadow-experiment")]
    if redundant && union_shadow {
        let unexplained = count_unexplained(seq, retained, read_seqs.unwrap_or(&[]));
        eprintln!("IVANKA_SHADOW len={} unexplained={unexplained}", seq.len());
        return unexplained;
    }
    0
}

#[cfg(feature = "u-shadow-experiment")]
pub(crate) fn count_unexplained(seq: &[u8], retained: &[Vec<u8>], read_seqs: &[Vec<u8>]) -> usize {
    let candidate = Cover::new(std::iter::once(seq));
    let kept = Cover::new(retained.iter().map(Vec::as_slice));
    read_seqs
        .chunks_exact(4)
        .filter(|pair| {
            let in_candidate =
                |at: usize| candidate.contains(&pair[at]) || candidate.contains(&pair[at + 1]);
            let in_kept = |at: usize| kept.contains(&pair[at]) || kept.contains(&pair[at + 1]);
            in_candidate(0) && in_candidate(2) && (!in_kept(0) || !in_kept(2))
        })
        .count()
}
