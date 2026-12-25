use super::*;

#[test]
fn near_identical_copy_is_not_a_distinct_pair() {
    let a = path(871, 1200);
    let b = near_identical(&a, 493);
    let mutual = mutual_percent(&kmers(&a), &kmers(&b));
    assert!((75..95).contains(&mutual), "mutual containment {mutual}");
    let composite = [a.as_slice(), b.as_slice()].concat();
    let (union, per_max, pair) = guard_measure(&composite, &[a.clone(), b.clone()]);
    assert!(!pair);
    assert!(per_max < union);
    let (shared, _, guarded) = guard_shared(&composite, &[a, b], 0, true);
    assert!(!guarded);
    assert_eq!(shared, per_max);
}

#[test]
fn distinct_haplotype_pair_still_uses_union() {
    let a = path(871, 1200);
    let b = path(493, 1200);
    let mutual = mutual_percent(&kmers(&a), &kmers(&b));
    assert!(mutual < 75, "mutual containment {mutual}");
    let composite = [a.as_slice(), b.as_slice()].concat();
    let (union, per_max, pair) = guard_measure(&composite, &[a.clone(), b.clone()]);
    assert!(pair);
    assert!(per_max < union);
    let (shared, _, guarded) = guard_shared(&composite, &[a, b], composite.len(), true);
    assert!(guarded);
    assert_eq!(shared, union);
}
