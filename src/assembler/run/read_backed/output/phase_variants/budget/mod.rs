//! Per-case attribution budget for component-attested near-copies.
//!
//! A component-attested path may bypass the near-copy gate, but the bypass is
//! bounded per append call: candidates compete for one budget of K-mer windows
//! that their single best parent does not explain, and the budget is allocated
//! in descending attribution order. A worse-attributed candidate therefore
//! cannot consume budget or an output slot that a better-attributed one needs.

mod append;
mod attribution;
mod rank;
mod select;
#[cfg(test)]
mod tests;

use super::{gate, rc, K};
pub(super) use append::append;
