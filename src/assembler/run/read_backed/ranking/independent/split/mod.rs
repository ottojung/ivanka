//! Experimental fusion-aware path emission.
//! A candidate that fuses two independently sampled genomes leaves a gap in
//! the original-pair span profile. Detection uses only read placements on the
//! candidate, so it stays reference-blind. Emission is feature-gated.
use super::placement::{Index, INSERT_MAX};
#[cfg(feature = "independent-fusion-split")]
use super::Entry;
use super::Reads;

#[cfg(any(feature = "independent-fusion-split", test))]
mod detect;
#[cfg(feature = "independent-fusion-split")]
mod emit;
#[cfg(test)]
mod fixtures;
#[cfg(any(feature = "independent-fusion-split", test))]
mod profile;
#[cfg(test)]
mod profile_tests;
#[cfg(test)]
mod tests;
#[cfg(feature = "independent-fusion-split")]
pub(in super::super) use emit::emit;
