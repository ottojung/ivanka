use super::{duplicate, prepare, HashSet};

#[test]
fn containment_is_not_reciprocal() {
    let a: HashSet<_> = (0..100).collect();
    let b: HashSet<_> = (0..150).collect();
    assert!(!duplicate(&a, &b));
    assert!(duplicate(&a, &a));
}

#[test]
fn nonstandard_invocations_do_not_allocate_reservoir() {
    assert!(prepare(false, &[vec![b'A'; 500]], &[50]).is_empty());
}
