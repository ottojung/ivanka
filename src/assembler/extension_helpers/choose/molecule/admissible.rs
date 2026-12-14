//! Extension coordinate admissibility, with an optional stderr-only record of
//! each rejected decision. The record never changes the decision.

/// Copies of one (molecule, coordinate) placement that still count as
/// independent evidence. The same predeclared design constant as the seed
/// gate, including the mutually exclusive `umi-copy-cap-*` sensitivity sweep.
#[cfg(feature = "umi-extension-coordinate-gate")]
pub(super) const COPY_CAP: u32 = if cfg!(feature = "umi-copy-cap-16") {
    16
} else if cfg!(feature = "umi-copy-cap-32") {
    32
} else if cfg!(feature = "umi-copy-cap-96") {
    96
} else if cfg!(feature = "umi-copy-cap-128") {
    128
} else if cfg!(feature = "umi-copy-cap-256") {
    256
} else if cfg!(feature = "umi-copy-cap-512") {
    512
} else if cfg!(feature = "umi-copy-cap-1024") {
    1024
} else {
    64
};

mod gate;
#[cfg(feature = "umi-decision-trace")]
mod trace;

use gate::gate;

pub(super) fn admissible(placements: &mut [(u32, u64)]) -> bool {
    let accepted = gate(placements);
    #[cfg(feature = "umi-decision-trace")]
    if !accepted {
        trace::record(placements);
    }
    accepted
}

#[cfg(all(test, feature = "umi-extension-coordinate-gate"))]
mod tests;

#[cfg(all(test, feature = "umi-extension-singleton-coordinate"))]
mod singleton_tests;
