use super::collect;
use super::collect_tests::{genome, pair, rc};
pub(super) use super::support::{Coordinates, COPY_CAP};
pub(super) use super::HashMap;

mod support_tests;

fn fragment(genome: &[u8], start: usize) -> Vec<Vec<u8>> {
    pair(
        &genome[start..start + 150],
        &rc(&genome[start + 120..start + 270]),
    )
}

#[test]
fn one_amplified_fragment_cannot_vouch_at_any_seed() {
    let genome = genome(1000);
    let coordinates = collect(&fragment(&genome, 200), &[]);
    assert!(!coordinates.support.is_empty());
    assert!(coordinates
        .support
        .keys()
        .all(|&k| !coordinates.admissible(k)));
}

#[test]
fn two_overlapping_fragments_vouch_somewhere() {
    let genome = genome(1000);
    let seqs = [fragment(&genome, 200), fragment(&genome, 209)].concat();
    let coordinates = collect(&seqs, &[]);
    assert!(coordinates
        .support
        .keys()
        .any(|&k| coordinates.admissible(k)));
}

#[test]
fn identical_coordinate_twice_stays_one_placement() {
    let genome = genome(1000);
    let seqs = [fragment(&genome, 200), fragment(&genome, 200)].concat();
    let coordinates = collect(&seqs, &[]);
    assert!(coordinates
        .support
        .values()
        .all(|entries| entries.len() == 1));
    assert!(coordinates.copies.values().all(|&copies| copies == 2));
    assert!(coordinates
        .support
        .keys()
        .all(|&k| !coordinates.admissible(k)));
}
