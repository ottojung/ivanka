use super::{admissible, COPY_CAP};

fn copies(molecule: u32, at: u64, count: usize) -> Vec<(u32, u64)> {
    vec![(molecule, at); count]
}

#[cfg(not(any(feature = "umi-copy-clamp", feature = "umi-copy-extension-clamp")))]
#[test]
fn one_copy_past_the_cap_cannot_vouch() {
    let mut placements = copies(3, 10, COPY_CAP as usize + 1);
    placements.push((4, 11));
    assert!(!admissible(&mut placements, &[]));
}

#[cfg(feature = "umi-copy-cap-16")]
#[test]
fn cap_16_sweep_admits_16_copies_and_rejects_17() {
    let mut placements = copies(3, 10, 16);
    placements.push((4, 11));
    assert!(admissible(&mut placements, &[]));
    let mut over = copies(3, 10, 17);
    over.push((4, 11));
    assert!(!admissible(&mut over, &[]));
}

#[cfg(feature = "umi-copy-cap-96")]
#[test]
fn cap_96_sweep_admits_96_copies_and_rejects_97() {
    let mut placements = copies(3, 10, 96);
    placements.push((4, 11));
    assert!(admissible(&mut placements, &[]));
    let mut over = copies(3, 10, 97);
    over.push((4, 11));
    assert!(!admissible(&mut over, &[]));
}

#[cfg(feature = "umi-copy-cap-128")]
#[test]
fn cap_128_sweep_admits_100_copies() {
    let mut placements = copies(3, 10, 100);
    placements.push((4, 11));
    assert!(admissible(&mut placements, &[]));
}

/// The seed-only attribution arm must not change the extension gate.
#[cfg(all(
    feature = "umi-copy-seed-independent",
    not(any(feature = "umi-copy-clamp", feature = "umi-copy-extension-clamp"))
))]
#[test]
fn seed_attribution_arm_leaves_extension_rejection() {
    let mut placements = copies(3, 10, COPY_CAP as usize + 1);
    placements.push((4, 11));
    assert!(!admissible(&mut placements, &[]));
}
