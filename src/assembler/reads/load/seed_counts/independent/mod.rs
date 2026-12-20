//! Amplification-bounded seed support.
//!
//! A (molecule, coordinate) placement is one original fragment however many
//! PCR copies carry it. Independent placements are a maximum matching between
//! molecules and coordinates: one molecule and one coordinate each vouch once,
//! so neither an amplified molecule nor a coordinate collision multiplies
//! evidence. Under `umi-copy-independent` support grants at most [`COPY_CAP`]
//! reads per independent placement; otherwise the ordinary cap gate applies.

use super::strand::Coordinates;
#[cfg(feature = "umi-copy-seed-independent")]
use super::strand::COPY_CAP;

#[cfg(feature = "umi-copy-seed-independent")]
mod matching;

/// Support for one k-mer after the coordinate gate. `support` is the ordinary
/// read/molecule count and `solid` the solidity unit.
pub(super) fn weighted(
    coordinates: &Coordinates,
    key: u64,
    reads: u32,
    support: u32,
    solid: u32,
) -> u32 {
    #[cfg(feature = "umi-copy-seed-independent")]
    {
        let independent = matching::matching(coordinates.entries(key));
        let bounded = reads.min(COPY_CAP.saturating_mul(independent));
        let bounded = bounded.max(solid.saturating_mul(independent));
        #[cfg(feature = "umi-decision-trace")]
        super::strand::trace::weight(key, reads, independent, support, bounded);
        return bounded;
    }
    #[cfg(not(feature = "umi-copy-seed-independent"))]
    {
        let _ = solid;
        if coordinates.admissible(key) {
            return support;
        }
        #[cfg(feature = "umi-decision-trace")]
        super::strand::trace::seed(coordinates, key, reads);
        0
    }
}

#[cfg(all(test, feature = "umi-copy-seed-independent"))]
mod tests;
