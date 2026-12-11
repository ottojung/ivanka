use super::{admissible, COPY_CAP};

fn copies(molecule: u32, at: u64, count: usize) -> Vec<(u32, u64)> {
    vec![(molecule, at); count]
}

#[test]
fn one_copy_past_the_cap_cannot_vouch() {
    let mut placements = copies(3, 10, COPY_CAP as usize + 1);
    placements.push((4, 11));
    assert!(!admissible(&mut placements));
}

#[cfg(feature = "umi-copy-cap-128")]
#[test]
fn cap_128_sweep_admits_100_copies() {
    let mut placements = copies(3, 10, 100);
    placements.push((4, 11));
    assert!(admissible(&mut placements));
}
