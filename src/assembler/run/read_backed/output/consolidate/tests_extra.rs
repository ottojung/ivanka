use super::consolidate_with_seeds;
use super::tests::{dna, entry};
use std::collections::HashSet;

#[test]
fn hamming_one_alternative_is_protected() {
    let long = dna(200, 3);
    let mut alt = long.clone();
    alt[100] = if alt[100] == b'A' { b'C' } else { b'A' };
    let mut entries = vec![entry(long), entry(alt.clone()), entry(alt)];
    consolidate_with_seeds(&mut entries, &[]);
    assert!(entries.len() >= 2);
}

#[test]
fn union_only_covered_candidate_is_consolidated() {
    let shared = dna(50, 8);
    let mut left = dna(40, 1);
    left.extend_from_slice(&shared);
    left.extend_from_slice(&dna(60, 9));
    let mut right = dna(60, 10);
    right.extend_from_slice(&shared);
    right.extend_from_slice(&dna(40, 2));
    let mut middle = dna(40, 1);
    middle.extend_from_slice(&shared);
    middle.extend_from_slice(&dna(40, 2));
    let mut entries = vec![entry(left), entry(right), entry(middle)];
    consolidate_with_seeds(&mut entries, &[]);
    assert_eq!(entries.len(), 2);
}

#[test]
fn empty_and_single_inputs_are_inert() {
    let mut empty: Vec<(String, Vec<u8>)> = vec![];
    consolidate_with_seeds(&mut empty, &[]);
    assert!(empty.is_empty());
    let mut single = vec![entry(dna(120, 7))];
    consolidate_with_seeds(&mut single, &[HashSet::from([1, 2, 3])]);
    assert_eq!(single.len(), 1);
}
