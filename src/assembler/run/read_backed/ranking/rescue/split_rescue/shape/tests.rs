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

#[test]
fn each_shape_limit_admits_its_exact_value() {
    // Lengths adding to exactly 115% of the base.
    assert!(shape(200, 115, 115));
    // Pieces of exactly 4:5.
    assert!(shape(1800, 800, 1000));
    // Just past each limit: 115.1%, a longer piece over two thirds, 4:5.
    assert!(!shape(1000, 570, 581) && !shape(1499, 1000, 1000) && !shape(1800, 799, 1000));
    let base: HashSet<_> = (0..100).collect();
    // The pieces share exactly a tenth of the larger and cover exactly 95%.
    let (a, b) = ((0..50).collect(), (45..95).collect());
    assert!(coverage(&base, &a, &b));
}
