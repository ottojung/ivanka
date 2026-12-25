use super::*;

#[test]
fn tandem_repeat_of_two_haplotypes_is_still_a_pair() {
    let a = path(871, 1200);
    let b = path(493, 1200);
    let tandem = [a.as_slice(), b.as_slice(), a.as_slice()].concat();
    let (_, _, pair) = guard_measure(&tandem, &[a, b]);
    assert!(pair);
}

#[test]
fn inverted_repeat_copy_is_not_a_distinct_pair() {
    let a = path(871, 1200);
    let inverted = rc(&a);
    assert_eq!(kmers(&a), kmers(&inverted));
    let composite = [a.as_slice(), inverted.as_slice()].concat();
    let (_, per_max, pair) = guard_measure(&composite, &[a.clone(), inverted.clone()]);
    assert!(!pair);
    let (shared, _, guarded) = guard_shared(&composite, &[a, inverted], 0, true);
    assert!(!guarded);
    assert_eq!(shared, per_max);
}
