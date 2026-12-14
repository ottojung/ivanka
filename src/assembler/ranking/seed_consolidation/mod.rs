#[cfg(feature = "seed-extension-consolidation-experiment")]
mod coverage;
#[cfg(feature = "seed-extension-consolidation-experiment")]
mod decide;
#[cfg(feature = "seed-extension-consolidation-experiment")]
mod pair;
#[cfg(feature = "seed-extension-consolidation-experiment")]
pub(super) use super::pair_shadow::count_unexplained;
#[cfg(all(test, feature = "seed-extension-consolidation-experiment"))]
pub(super) use super::selection::select_supported_contigs_with_kmers;
#[cfg(feature = "seed-extension-consolidation-experiment")]
pub(super) use super::{rolling_canonical_kmers, HashSet, K};

// Supplied seeds are extended before ranking and the whole protected prefix is
// exempt from ordinary suppression. Two protected extensions can still carry
// the same evidence; consolidation withholds one only when the retained union
// already holds all of its k-mers and every original read pair.
pub(super) fn apply(
    candidates: &mut Vec<(usize, (Vec<u8>, usize))>,
    protected: usize,
    reads: Option<&[Vec<u8>]>,
) {
    #[cfg(not(feature = "seed-extension-consolidation-experiment"))]
    let _ = (candidates, protected, reads);
    #[cfg(feature = "seed-extension-consolidation-experiment")]
    decide::run(candidates, protected, reads);
}

#[cfg(all(test, feature = "seed-extension-consolidation-experiment"))]
mod tests;
