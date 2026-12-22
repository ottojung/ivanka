use super::BOUND;

#[test]
fn bound_is_one_by_default_and_three_for_the_experiment() {
    #[cfg(not(feature = "residual-alt-retry-experiment"))]
    assert_eq!(BOUND, 1);
    #[cfg(feature = "residual-alt-retry-experiment")]
    assert_eq!(BOUND, 3);
    assert!(BOUND <= 3);
}

#[test]
fn ranked_sources_are_sliced_to_the_bound() {
    let alts = [5, 2, 9, 1];
    #[cfg(not(feature = "residual-alt-retry-experiment"))]
    assert_eq!(&alts[..alts.len().min(BOUND)], &[5]);
    #[cfg(feature = "residual-alt-retry-experiment")]
    assert_eq!(&alts[..alts.len().min(BOUND)], &[5, 2, 9]);
}
