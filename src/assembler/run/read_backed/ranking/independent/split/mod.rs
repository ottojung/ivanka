//! Fusion-aware path emission (default build feature).
//! A candidate that fuses two independently sampled genomes leaves a gap in
//! the original-pair span profile. Detection uses only read placements on the
//! candidate, so it stays reference-blind. Emission is on in default builds.
use super::placement::Index;
#[cfg(any(feature = "independent-fusion-split", test))]
use super::placement::INSERT_MAX;
use super::{Entry, Reads};

mod collapse;

#[cfg(any(feature = "independent-fusion-split", test))]
mod detect;
#[cfg(feature = "independent-fusion-split")]
mod emit;
#[cfg(test)]
mod fixtures;
mod profile;
#[cfg(test)]
mod profile_tests;
#[cfg(test)]
mod tests;
pub(in super::super) use collapse::collapsed;
#[cfg(feature = "independent-fusion-split")]
pub(in super::super) use emit::emit;
