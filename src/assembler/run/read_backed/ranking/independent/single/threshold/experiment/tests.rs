use super::reject;
#[cfg(feature = "umi-independent-placed-boundary-experiment")]
use super::supplement;

#[cfg(feature = "umi-independent-placed-boundary-experiment")]
#[test]
fn assigned_share_judges_a_supplementary_component() {
    // counts = [unknown, primary, other, ambiguous]
    assert!(supplement([0, 411, 89, 0], 10156, 500, 89, true));
    assert!(!supplement([0, 411, 89, 0], 10156, 500, 0, true));
    assert!(!supplement([0, 40, 5, 0], 10156, 500, 5, true));
}

#[cfg(feature = "umi-independent-placed-boundary-experiment")]
#[test]
fn placed_boundary_bypasses_only_the_early_rejection() {
    assert!(!reject(0, 500));
    assert!(supplement([0, 440, 60, 0], 10156, 500, 60, true));
    assert!(!supplement([0, 441, 59, 0], 10156, 500, 59, true));
}

#[cfg(not(feature = "umi-independent-placed-boundary-experiment"))]
#[test]
fn historical_rejection_is_unchanged_by_default() {
    assert!(reject(99, 500));
    assert!(reject(100, 1001));
    assert!(!reject(100, 1000));
}
