//! Reopen a repeat-collapsed cycle at the original-fragment coverage minimum.
//!
//! An emitted cycle duplicates its terminal overlap, so the same repeat is
//! present at both ends of the written sequence. When the repeat junction is
//! itself supported by reads (an LTR-like join), `locate` cannot name a
//! reopening point. Original read pairs still bound the true origin: no
//! fragment crosses it, so the number of fragments spanning a position
//! collapses there. The duplicated seam is excluded and the center of the
//! deepest remaining dip is selected.
mod coverage;
mod index;
mod locate;
mod place;
mod profile;
#[cfg(feature = "reopened-rotation-experiment")]
mod rotation;
#[cfg(test)]
mod tests;
use super::{encode, Reads, K};
pub(in super::super) use locate::locate;
