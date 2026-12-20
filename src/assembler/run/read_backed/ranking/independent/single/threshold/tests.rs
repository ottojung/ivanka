use super::{accepted, near_boundary};

#[test]
fn boundary_uncertainty_decreases_with_sample_size() {
    assert!(near_boundary(1500, 10000));
    assert!(near_boundary(1423, 10000));
    assert!(!near_boundary(1380, 10000));
    assert!(!near_boundary(14230, 100000));
}

#[test]
fn never_accept_low_support_or_invalid_counts() {
    assert!(!near_boundary(5, 100));
    assert!(!near_boundary(11, 100));
    assert!(!near_boundary(0, 0));
    assert!(!near_boundary(101, 100));
}
#[test]
fn missing_membership_may_make_abundance_boundary_possible() {
    let counts = [1000, 85000, 14000, 0];
    assert!(accepted(counts, 100000, true));
    assert!(!accepted(counts, 100000, false));
}

#[test]
fn ambiguity_is_not_missing_evidence_and_high_missingness_is_rejected() {
    assert!(!accepted([0, 85000, 14000, 1000], 100000, true));
    assert!(!accepted([1000, 7800, 1200, 0], 10000, true));
    assert!(!accepted([400, 8550, 1050, 0], 10000, true));
    assert!(!accepted([100, 8500, 1400, 0], 9999, true));
}

#[cfg(feature = "umi-independent-placed-boundary-experiment")]
use super::{placed_boundary, supplement};

#[cfg(feature = "umi-independent-placed-boundary-experiment")]
#[test]
fn assigned_share_judges_a_supplementary_component() {
    // counts = [unknown, primary, other, ambiguous]
    assert!(placed_boundary([0, 411, 89, 0]));
    assert!(placed_boundary([0, 440, 60, 0]));
    assert!(!placed_boundary([0, 441, 59, 0]));
    assert!(!placed_boundary([0, 40, 5, 0]));
}

#[cfg(feature = "umi-independent-placed-boundary-experiment")]
#[test]
fn supplement_keeps_a_nonzero_exact_floor() {
    assert!(!supplement([0, 411, 89, 0], 10156, 500, 0, true));
    assert!(supplement([0, 411, 89, 0], 10156, 500, 89, true));
}
