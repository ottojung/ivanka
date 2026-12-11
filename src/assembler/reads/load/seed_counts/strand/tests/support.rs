use super::{admissible, COPY_CAP};

#[test]
fn independent_coordinates_needs_two_molecules() {
    assert!(!admissible(&[(3, 10, 1), (3, 20, 1)]));
    assert!(!admissible(&[(3, 10, 1)]));
    assert!(!admissible(&[]));
    assert!(!admissible(&[(3, 10, 1), (4, 10, 1)]));
    assert!(admissible(&[(3, 10, 1), (4, 11, 1)]));
    assert!(admissible(&[(3, 10, 1), (4, 10, 1), (4, 11, 1)]));
}

#[test]
fn amplification_dominated_placement_cannot_vouch() {
    assert!(!admissible(&[(3, 10, COPY_CAP + 1), (4, 11, 1)]));
    assert!(!admissible(&[(3, 10, 1), (4, 11, COPY_CAP + 1)]));
    assert!(admissible(&[(3, 10, COPY_CAP), (4, 11, COPY_CAP)]));
}
