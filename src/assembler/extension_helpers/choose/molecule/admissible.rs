//! Extension coordinate admissibility, with an optional stderr-only record of
//! each decision. The record never changes the decision.

#[cfg(feature = "umi-extension-coordinate-gate")]
mod cap;
#[cfg(feature = "umi-extension-coordinate-gate")]
use cap::{evidence, COPY_CAP};
#[cfg(all(
    not(feature = "umi-extension-umi-collapse-experiment"),
    feature = "umi-extension-coordinate-sum-experiment"
))]
mod coordinate_sum;
mod dispatch;
#[cfg(all(
    not(feature = "umi-extension-umi-collapse-experiment"),
    not(feature = "umi-extension-coordinate-sum-experiment")
))]
mod gate;
#[cfg(any(feature = "umi-decision-trace", feature = "umi-decision-trace-all"))]
mod trace;
#[cfg(feature = "umi-extension-umi-collapse-experiment")]
mod umi_collapse;

pub(super) fn admissible(placements: &mut [(u32, u64)], molecule_umis: &[String]) -> bool {
    let accepted = dispatch::gate(placements, molecule_umis);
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

#[cfg(all(test, feature = "umi-extension-umi-collapse-experiment"))]
mod umi_collapse_tests;
