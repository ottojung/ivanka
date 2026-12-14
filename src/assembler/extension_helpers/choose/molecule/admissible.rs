//! Extension coordinate admissibility, with an optional stderr-only record of
//! each decision. The record never changes the decision.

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

#[cfg(feature = "umi-extension-coordinate-sum-experiment")]
mod coordinate_sum;
#[cfg(not(feature = "umi-extension-coordinate-sum-experiment"))]
mod gate;
#[cfg(any(feature = "umi-decision-trace", feature = "umi-decision-trace-all"))]
mod trace;

pub(super) fn admissible(placements: &mut [(u32, u64)]) -> bool {
    #[cfg(feature = "umi-extension-coordinate-sum-experiment")]
    let accepted = coordinate_sum::gate(placements);
    #[cfg(not(feature = "umi-extension-coordinate-sum-experiment"))]
    let accepted = gate::gate(placements);
    #[cfg(feature = "umi-decision-trace-all")]
    trace::record_all(placements, accepted);
    #[cfg(all(
        feature = "umi-decision-trace",
        not(feature = "umi-decision-trace-all")
    ))]
    if !accepted {
        trace::record(placements);
    }
    accepted
}

#[cfg(all(test, feature = "umi-extension-coordinate-gate"))]
mod tests;

#[cfg(all(test, feature = "umi-extension-singleton-coordinate"))]
mod singleton_tests;
