//! Candidate 31-mer occurrences, retaining both sequence orientations.
mod build;
mod cap;
pub(super) type Key = u64;
use super::{encode, FastMap, K};
pub(super) use build::build;
pub(super) type Hits = FastMap<Key, Vec<(usize, usize)>>;
