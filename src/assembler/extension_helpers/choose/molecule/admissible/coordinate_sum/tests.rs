use super::gate;
use super::COPY_CAP;

fn copies(molecule: u32, at: u64, count: u32) -> Vec<(u32, u64)> {
    vec![(molecule, at); count as usize]
}

#[test]
fn two_eligible_coordinates_admit() {
    assert!(gate(&[(1, 10), (2, 11)]));
}

#[test]
fn one_coordinate_rejects_even_with_two_molecules() {
    assert!(!gate(&[(1, 10), (2, 10)]));
}

#[test]
fn empty_rejects() {
    assert!(!gate(&[]));
}

#[test]
fn a_coordinate_past_the_cap_is_ineligible() {
    let mut placements = copies(1, 10, COPY_CAP);
    placements.push((2, 11));
    assert!(gate(&placements));
    placements.push((3, 10));
    assert!(!gate(&placements));
}

#[test]
fn copies_at_one_coordinate_sum_across_molecules() {
    // Each molecule alone is under the cap, but together the coordinate is
    // amplification-dominated.  The per-molecule gate would admit molecule 1
    // against molecule 3 at coordinate 11; the coordinate-sum model does not.
    let half = COPY_CAP / 2 + 1;
    let mut placements = copies(1, 10, half);
    placements.extend(copies(2, 10, half));
    placements.push((3, 11));
    assert!(!gate(&placements));
}

#[test]
fn one_molecule_at_two_coordinates_admits() {
    // The hypothesis under test: distinct coordinates are independent
    // fragment evidence even when the UMI token is identical.
    assert!(gate(&[(1, 10), (1, 11)]));
}

#[test]
fn exactly_at_the_cap_still_counts() {
    let mut placements = copies(1, 10, COPY_CAP);
    placements.push((2, 11));
    assert!(gate(&placements));
}
