use super::{extension_impl, represent};
use super::{fixtures, sequence};
use std::collections::HashSet;

#[test]
fn extends_only_intact_observations_in_original_orientation() {
    let old = sequence(70, 18);
    let mut longer = sequence(40, 29);
    longer.extend(&old);
    let other = sequence(180, 83);
    let mut selected = vec![old.clone()];
    let mut represented = HashSet::new();
    represent::cover(&mut represented, &old);
    extension_impl::extend(
        &mut selected,
        &mut represented,
        &[(other, 100), (fixtures::rc(&longer), 20)],
    );
    assert_eq!(selected, vec![longer]);
}

#[test]
fn keeps_existing_fragment_when_extension_adds_no_distinct_keys() {
    let old = vec![b'A'; 60];
    let mut selected = vec![old.clone()];
    let mut represented = HashSet::new();
    represent::cover(&mut represented, &old);
    extension_impl::extend(&mut selected, &mut represented, &[(vec![b'A'; 90], 20)]);
    assert_eq!(selected, vec![old]);
}

#[cfg(feature = "residual-fragment-emission")]
#[test]
fn residual_fragment_is_emitted_without_supplied_seeds() {
    let fragment = sequence(270, 17);
    let reads = fixtures::paired_library(&fragment, 20);
    let mut output = vec![(">p".to_string(), sequence(270, 99))];
    assert_eq!(super::super::extension::residual(&mut output, &reads, 3), 1);
    assert_eq!(output[1].1, fragment);
    assert_eq!(super::super::extension::residual(&mut output, &reads, 3), 0);
}

#[cfg(feature = "residual-fragment-tails")]
#[test]
fn residual_tail_emits_only_uncovered_suffix() {
    let fragment = sequence(270, 17);
    let reads = fixtures::paired_library(&fragment, 20);
    let mut output = vec![(">p".to_string(), fragment[..200].to_vec())];
    assert_eq!(super::super::extension::residual(&mut output, &reads, 3), 1);
    assert_eq!(output[1].1, fragment[170..].to_vec());
}
