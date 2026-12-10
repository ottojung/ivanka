//! H4: keep the mask pair and append distinct rule-R near-copies.
//! Default off; no truth, reference or score enters this module.
mod emit;
#[cfg(feature = "rescue-pair-replacement")]
mod extend;
#[cfg(feature = "rescue-pair-replacement")]
mod measure;
#[cfg(all(test, feature = "rescue-pair-replacement"))]
mod tests;
#[cfg(feature = "rescue-pair-replacement")]
use super::{rc, rolling_canonical_kmers};
pub(super) use emit::emit;
