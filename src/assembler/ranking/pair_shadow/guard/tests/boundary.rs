use super::*;

#[test]
fn distinct_boundary_is_strict_at_75_percent() {
    let a: HashSet<u64> = (0..100).collect();
    let mut below: HashSet<u64> = (0..74).collect();
    below.extend(1000..1026);
    assert!(distinct(&a, &below));
    let mut exactly: HashSet<u64> = (0..75).collect();
    exactly.extend(2000..2025);
    assert!(!distinct(&a, &exactly));
}

#[test]
fn short_fragment_never_forms_a_pair() {
    let a = path(871, 1200);
    let b = path(493, 1200);
    let fragment = a[..400].to_vec();
    let (_, _, pair) = guard_measure(&fragment, &[a.clone(), b]);
    assert!(!pair);
    let (_, short, guarded) = guard_shared(&fragment, &[a], 0, true);
    assert!(!guarded);
    assert!(short);
}
