//! The limits on which pool paths, and which pairs of them, the rescue may use.
use super::support::Fit;
#[cfg(test)]
use super::support::{admitted, fit};
use super::K;

/// One output of at least 500 letters, and at least two paths in the pool.
pub(super) fn worth_rescuing(outputs: usize, pool: usize, len: usize) -> bool {
    !(outputs != 1 || pool < 2 || len < 500)
}

/// At least 95% of the path's windows are covered by read windows.
pub(super) fn covered(len: usize, coverage: usize) -> bool {
    coverage * 100 >= (len - K + 1) * 95
}

/// Two paths within 4:5 of each other's length.
pub(super) fn comparable(x: usize, y: usize) -> bool {
    x.min(y) * 5 >= x.max(y) * 4
}

/// The pair explains 90% of the placed pairs, and its smaller side alone 10% of all.
pub(super) fn explains(fit: &Fit, placed: usize, total: usize) -> bool {
    fit.union * 100 >= placed * 90 && fit.smaller * 100 >= total * 10
}

#[cfg(test)]
mod tests;
