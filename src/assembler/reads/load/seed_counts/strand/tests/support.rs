use super::support::Coordinates;
use super::HashMap;

fn coordinates(entries: &[(u32, u64, u32)]) -> Coordinates {
    let support = entries.iter().map(|&(molecule, at, _)| (molecule, at)).collect();
    let copies = entries
        .iter()
        .map(|&(molecule, at, copies)| ((molecule, at), copies))
        .collect();
    Coordinates::new(HashMap::from([(0u64, support)]), copies)
}

#[test]
fn independent_coordinates_needs_two_molecules() {
    assert!(!coordinates(&[(3, 10, 1), (3, 20, 1)]).admissible(0));
    assert!(!coordinates(&[(3, 10, 1)]).admissible(0));
    assert!(!coordinates(&[]).admissible(0));
    assert!(!coordinates(&[(3, 10, 1), (4, 10, 1)]).admissible(0));
    assert!(coordinates(&[(3, 10, 1), (4, 11, 1)]).admissible(0));
    assert!(coordinates(&[(3, 10, 1), (4, 10, 1), (4, 11, 1)]).admissible(0));
}

#[test]
fn amplification_dominated_placement_cannot_vouch() {
    use super::support::COPY_CAP;
    assert!(!coordinates(&[(3, 10, COPY_CAP + 1), (4, 11, 1)]).admissible(0));
    assert!(!coordinates(&[(3, 10, 1), (4, 11, COPY_CAP + 1)]).admissible(0));
    assert!(coordinates(&[(3, 10, COPY_CAP), (4, 11, COPY_CAP)]).admissible(0));
}
