use super::end_adjacent;
use std::collections::HashMap;

fn map(pairs: &[(u64, usize)]) -> HashMap<u64, Vec<usize>> {
    let mut map: HashMap<u64, Vec<usize>> = HashMap::new();
    for &(kmer, position) in pairs {
        map.entry(kmer).or_default().push(position);
    }
    map
}

fn collinear(indexes: &[u64], offset: usize) -> HashMap<u64, Vec<usize>> {
    let pairs = indexes
        .iter()
        .copied()
        .enumerate()
        .map(|(i, k)| (k, i + offset));
    map(&pairs.collect::<Vec<_>>())
}

#[test]
fn accepts_right_adjacent_extension() {
    let short: Vec<u64> = (0..100).collect();
    let positions = collinear(&short, 0);
    assert!(end_adjacent(&short, &positions, 0, 150));
}

#[test]
fn accepts_left_adjacent_extension() {
    let short: Vec<u64> = (0..100).collect();
    let positions = collinear(&short, 20);
    assert!(end_adjacent(&short, &positions, 20, 120));
}

#[test]
fn rejects_internal_insertion() {
    // Dominant offset 20, but the first anchored short index is 8: the
    // unmatched long segment is on the left and the anchors do not reach
    // the short end adjacent to it.
    let short: Vec<u64> = (100..200).collect();
    let positions = map(&[(108, 28), (109, 29)]);
    assert!(!end_adjacent(&short, &positions, 20, 220));
}

#[test]
fn rejects_mapping_that_stops_short_of_right_end() {
    // The last anchored index is 93, leaving six positions unanchored.
    let short: Vec<u64> = (0..100).collect();
    let positions = collinear(&short[..94], 0);
    assert!(!end_adjacent(&short, &positions, 0, 150));
}

#[test]
fn rejects_empty_mapping() {
    let short: Vec<u64> = (0..100).collect();
    assert!(!end_adjacent(&short, &HashMap::new(), 0, 150));
}
