//! Each extension limit at its exact value (output lock, audit B).
use super::end_adjacent;
use std::collections::HashMap;

fn dna(mut x: u64, len: usize) -> Vec<u8> {
    let mut next = || {
        x = x
            .wrapping_mul(6364136223846793005)
            .wrapping_add(1442695040888963407);
        b"ACGT"[(x >> 33) as usize % 4]
    };
    (0..len).map(|_| next()).collect()
}

#[test]
fn anchors_may_start_or_stop_exactly_five_words_from_an_end() {
    let short: Vec<u64> = (0..20).collect();
    let from_five: HashMap<u64, Vec<usize>> = (5..20).map(|k| (k, vec![k as usize + 3])).collect();
    assert!(end_adjacent(&short, &from_five, 3, 23));
    let to_fourteen: HashMap<u64, Vec<usize>> = (0..15).map(|k| (k, vec![k as usize])).collect();
    assert!(end_adjacent(&short, &to_fourteen, 0, 30));
}

#[test]
fn paths_sharing_exactly_90_percent_of_their_words_are_near_identical() {
    let core = dna(3, 930);
    let a = [core.as_slice(), &dna(5, 100)].concat();
    let b = [core.as_slice(), &dna(7, 100)].concat();
    assert!(super::super::containment::near_identical(&a, &b));
}

#[test]
fn an_extension_of_exactly_one_percent_needs_no_new_reads() {
    let short = dna(11, 1000);
    let long = [short.as_slice(), &dna(13, 10)].concat();
    assert!(super::super::evidence::supported_terminal_extension(
        &short, 10, &long, 10
    ));
}
