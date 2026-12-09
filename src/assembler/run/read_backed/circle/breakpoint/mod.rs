//! Choose a reopening point for a repeat-collapsed cycle.
//!
//! A junction unsupported by any read is preferred when one exists. An
//! LTR-like join is supported by reads that match the other repeat copy, so
//! fragment coverage selects the reopening point instead.
mod dip;
mod locate;
use super::support::SPAN;
use super::{encode, Reads, K};
pub(super) use dip::locate as dip;
pub(super) use locate::locate;
