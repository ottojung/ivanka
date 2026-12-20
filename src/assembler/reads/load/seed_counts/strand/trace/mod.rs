//! Diagnostic per-decision records for the seed admissibility gate.
//!
//! Everything here writes to stderr and is compiled only behind
//! `umi-decision-trace`. A traced build must still produce byte-identical
//! FASTA output: these functions observe the sealed coordinate map and never
//! change a count or a decision.
pub(super) use super::clamp::evidence;
pub(super) use super::support::COPY_CAP;
pub(super) use super::Coordinates;
use super::HashMap;

mod classify;
mod copy;
mod geometry;
mod seed;

pub(crate) use copy::distribution;
pub(crate) use geometry::insert;
pub(crate) use seed::{seed, weight};

pub(super) type Copies = HashMap<(u32, u64), u32>;
