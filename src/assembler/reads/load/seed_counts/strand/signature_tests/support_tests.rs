use super::{Coordinates, HashMap, COPY_CAP};

fn coordinates(entries: &[(u32, u32)]) -> Coordinates {
    let support = entries.iter().map(|&(molecule, _)| (molecule, 0)).collect();
    let copies = entries
        .iter()
        .map(|&(molecule, n)| ((molecule, 0), n))
        .collect();
    Coordinates::new(HashMap::from([(0u64, support)]), copies)
}

#[test]
fn one_amplified_coordinate_is_not_independent() {
    assert_eq!(COPY_CAP, 64);
    assert!(!coordinates(&[(0, COPY_CAP + 1)]).admissible(0));
    assert!(!coordinates(&[(0, COPY_CAP)]).admissible(0));
    assert!(coordinates(&[(0, COPY_CAP), (1, 1)]).admissible(0));
    assert!(!coordinates(&[(0, COPY_CAP + 1), (1, 1)]).admissible(0));
    assert!(!coordinates(&[(0, 1), (1, COPY_CAP + 1)]).admissible(0));
}
