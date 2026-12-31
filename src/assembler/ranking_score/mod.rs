use super::reads::{rolling_canonical_kmers, FastMap};
mod extension;
mod order;
mod rank;
pub(super) use rank::ranked_candidates;

#[cfg(test)]
use super::ranking::select_supported_contigs;

// Variant-specific evidence is separate from the primary ranking score.
mod snv;
pub(super) use snv::supported_snv_alternative;

#[cfg(test)]
mod tests;
#[cfg(test)]
mod tests_bounds;
#[cfg(test)]
mod tests_extension;
#[cfg(test)]
mod tests_mosaic;
