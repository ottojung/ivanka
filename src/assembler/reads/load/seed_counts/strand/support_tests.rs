use super::support::Coordinates;
use super::HashMap;

fn coordinates(entries: &[(u32, u64, u32)]) -> Coordinates {
    let support = entries
        .iter()
        .map(|&(molecule, at, _)| (molecule, at))
        .collect();
    let copies = entries.iter().map(|&(m, at, c)| ((m, at), c)).collect();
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
    use super::cap::COPY_CAP;
    assert!(!coordinates(&[(3, 10, COPY_CAP + 1), (4, 11, 1)]).admissible(0));
    assert!(!coordinates(&[(3, 10, 1), (4, 11, COPY_CAP + 1)]).admissible(0));
    assert!(coordinates(&[(3, 10, COPY_CAP), (4, 11, COPY_CAP)]).admissible(0));
}

#[test]
fn primary_cap_is_64_without_a_sweep_feature() {
    use super::cap::COPY_CAP;
    #[cfg(not(any(
        feature = "umi-copy-cap-16",
        feature = "umi-copy-cap-20",
        feature = "umi-copy-cap-24",
        feature = "umi-copy-cap-28",
        feature = "umi-copy-cap-32",
        feature = "umi-copy-cap-96",
        feature = "umi-copy-cap-128",
        feature = "umi-copy-cap-256",
        feature = "umi-copy-cap-512",
        feature = "umi-copy-cap-1024"
    )))]
    assert_eq!(COPY_CAP, 64);
}

#[cfg(feature = "umi-copy-cap-128")]
#[test]
fn cap_128_sweep_admits_100_copies_and_rejects_129() {
    assert!(coordinates(&[(3, 10, 100), (4, 11, 1)]).admissible(0));
    assert!(!coordinates(&[(3, 10, 129), (4, 11, 1)]).admissible(0));
}
