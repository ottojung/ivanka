use super::admissible;

fn copies(molecule: u32, at: u64, count: usize) -> Vec<(u32, u64)> {
    vec![(molecule, at); count]
}

#[test]
fn singleton_molecules_share_one_coordinate() {
    let mut placements = vec![(3, 10), (4, 10)];
    assert!(admissible(&mut placements, &[]));
    let mut distinct = vec![(3, 10), (4, 11)];
    assert!(admissible(&mut distinct, &[]));
}

#[test]
fn copies_at_one_coordinate_still_need_distinct_molecules() {
    let mut amplified = copies(3, 10, 2);
    amplified.push((4, 10));
    assert!(!admissible(&mut amplified, &[]));
    let mut single = copies(3, 10, 1);
    single.extend(copies(3, 11, 1));
    assert!(!admissible(&mut single, &[]));
}
