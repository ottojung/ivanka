mod gate;
#[cfg(test)]
mod gate_bounds;
#[cfg(feature = "haplotype-cluster-experiment")]
mod haplotype;
mod near_copy;
mod novel_append;
#[cfg(all(test, feature = "haplotype-cluster-experiment"))]
mod tests;
use super::{rc, K};
pub(super) use novel_append::append_novel;
