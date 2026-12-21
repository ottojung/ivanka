mod lineage;
mod phase_variants;
pub(super) use super::{rc, K};
pub(crate) use lineage::retain as retain_siblings;
pub(crate) use phase_variants::{append, append_late, append_novel};
