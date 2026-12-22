//! Error-tolerant pair-prefix multiplicity of one supplementary component.
//!
//! Radius-1 clustering recovers copies split by one sequencing error while
//! separated fragments stay apart. It is single linkage, so a chain of
//! one-substitution steps can merge keys whose ends are farther apart.

mod component;
mod graph;
mod neighbours;
mod report;
mod summary;

pub(crate) use self::graph::summarize_tolerant;
pub(crate) use self::report::line;
pub(crate) use self::summary::Summary;
use super::{canonical, summary::counts, Index, Key, Reads, AMPLIFIED_AT, DUP_FLOOR};

pub(crate) fn support(component: &Index<'_>, reads: &Reads) -> Summary {
    summarize_tolerant(super::keys(component, reads))
}
