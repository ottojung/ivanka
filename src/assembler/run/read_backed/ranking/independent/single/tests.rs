//! The single-component supplement's limits at their exact values (output lock, audit B).
use super::{disjoint, threshold::repair_cycle, K};

fn random(len: usize, mut seed: u64) -> Vec<u8> {
    (0..len)
        .map(|_| {
            seed = seed
                .wrapping_mul(6364136223846793005)
                .wrapping_add(1442695040888963407);
            b"ACGT"[(seed >> 33) as usize % 4]
        })
        .collect()
}

#[test]
fn sharing_exactly_five_percent_of_the_windows_is_still_disjoint() {
    // b has 200 windows; a holds its first 10 (5%) or 11.
    let b = random(199 + K, 7);
    assert!(disjoint(&b[..K + 9], &b));
    assert!(!disjoint(&b[..K + 10], &b));
}

#[test]
fn exactly_two_thirds_placed_needs_no_repair() {
    assert!(!repair_cycle(200, 300));
    assert!(repair_cycle(199, 300));
}
