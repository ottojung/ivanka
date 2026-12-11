use super::select::choose;
use std::collections::HashSet;

fn set(range: std::ops::Range<u64>) -> HashSet<u64> {
    range.collect()
}

fn lengths(n: usize) -> Vec<usize> {
    vec![1000; n]
}

fn covered(n: usize) -> Vec<usize> {
    vec![970; n]
}

#[test]
fn prefers_the_most_divergent_supported_entry() {
    let sets = vec![set(0..100), set(0..100), set(0..50), set(0..10)];
    let chosen = choose(&sets, &lengths(4), &covered(4), &[5, 5, 1, 9], 1, 8);
    assert_eq!(chosen, vec![3, 2]);
}

#[test]
fn respects_the_output_cap_and_alternative_limit() {
    let sets = vec![set(0..100), set(0..50), set(0..10), set(200..260)];
    assert_eq!(
        choose(&sets, &lengths(4), &covered(4), &[0; 4], 1, 2),
        vec![3]
    );
    let sets = (0..8)
        .map(|i| set(i * 100..i * 100 + 100))
        .collect::<Vec<_>>();
    assert_eq!(
        choose(&sets, &lengths(8), &covered(8), &[0; 8], 1, 16).len(),
        3
    );
}

#[test]
fn rejects_near_duplicates_and_uncovered_entries() {
    let sets = vec![set(0..100), set(0..95), set(500..620)];
    let mut coverage = covered(3);
    coverage[2] = 10;
    let chosen = choose(&sets, &lengths(3), &coverage, &[0; 3], 1, 8);
    assert!(chosen.is_empty());
}
