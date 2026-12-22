use super::{first_accepted, BOUND};

#[test]
fn first_accepted_tries_sources_in_order_and_stops_at_the_first_success() {
    let mut seen = Vec::new();
    let out = first_accepted(vec![1, 2, 3], |source| {
        seen.push(source);
        (source == 2).then_some(source * 10)
    });
    assert_eq!(out, Some(20));
    assert_eq!(seen, [1, 2]);
}

#[test]
fn first_accepted_reports_none_when_every_source_fails() {
    assert_eq!(first_accepted(vec![1, 2, 3], |_| None::<u8>), None);
}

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
