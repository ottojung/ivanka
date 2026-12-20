//! Default-off conditioning of the supplementary-component decision on the
//! pairs actually assigned to a component. Unplaceable pairs carry no
//! component information, so counting them in the denominator can hide a
//! dense component; the historical path stays the default.
use super::accepted;
#[cfg(feature = "umi-independent-placed-boundary-experiment")]
use super::near_boundary;

/// Historical absolute floor and majority-of-every-pair test, split out so the
/// experiment can bypass only this early rejection.
pub(crate) fn reject(exact: usize, placed: usize) -> bool {
    #[cfg(not(feature = "umi-independent-placed-boundary-experiment"))]
    {
        exact < 100 || exact * 10 < placed
    }
    #[cfg(feature = "umi-independent-placed-boundary-experiment")]
    {
        let _ = (exact, placed);
        false
    }
}

#[cfg(feature = "umi-independent-placed-boundary-experiment")]
fn placed_boundary(counts: [usize; 4]) -> bool {
    let assigned = counts[1] + counts[2];
    assigned >= 100 && near_boundary(counts[2], assigned)
}

/// Supplementary-component decision. The historical path keeps the absolute
/// exact count and the all-pair majority; the experiment keeps the sample
/// floor but judges abundance on assigned pairs.
pub(crate) fn supplement(
    counts: [usize; 4],
    total: usize,
    placed: usize,
    exact: usize,
    repair_cycle: bool,
) -> bool {
    #[cfg(feature = "umi-independent-placed-boundary-experiment")]
    {
        let _ = (total, repair_cycle);
        exact > 0 && exact * 10 >= placed && placed_boundary(counts)
    }
    #[cfg(not(feature = "umi-independent-placed-boundary-experiment"))]
    {
        let _ = (placed, exact);
        accepted(counts, total, repair_cycle)
    }
}

#[cfg(test)]
mod tests;
