use super::{coverage, shape};
use std::collections::HashSet;

#[test]
fn requires_comparable_short_paths_covering_baseline_words() {
    assert!(shape(1800, 1000, 1000));
    assert!(!shape(1000, 1000, 1000));
    assert!(!shape(1800, 600, 1100));
    let base: HashSet<_> = (0..100).collect();
    let a = (0..60).collect();
    let b = (40..100).collect();
    assert!(coverage(&base, &a, &b));
    let incomplete = (40..90).collect();
    assert!(!coverage(&base, &a, &incomplete));
    let disjoint = (60..100).collect();
    assert!(!coverage(&base, &a, &disjoint));
}
