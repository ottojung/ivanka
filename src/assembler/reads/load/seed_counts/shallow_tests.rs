use super::SeedCounts;
fn at(typical: u32) -> SeedCounts {
    SeedCounts {
        typical,
        ..Default::default()
    }
}
#[test]
fn a_sample_is_shallow_only_below_a_typical_count_of_45() {
    assert!(at(1).shallow() && at(44).shallow());
    assert!(!at(45).shallow() && !at(0).shallow());
    // Shallow is about depth alone; the floor stays solid.
    assert!(!at(30).thin());
}
