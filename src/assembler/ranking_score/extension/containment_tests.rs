//! The containment and near-identity limits at their exact values (output lock, beta.1 sample).
use super::containment::{near_identical, terminal_extension};

fn dna(len: usize, mut x: u64) -> Vec<u8> {
    (0..len)
        .map(|_| {
            x = x
                .wrapping_mul(6364136223846793005)
                .wrapping_add(1442695040888963407);
            b"ACGT"[(x >> 33) as usize % 4]
        })
        .collect()
}

#[test]
fn a_prefix_holding_exactly_95_percent_of_the_longer_words_is_an_extension() {
    let long = dna(230, 21); // 200 words
    assert!(terminal_extension(&long[..220], &long)); // 190 words
    assert!(!terminal_extension(&long[..219], &long)); // 189 words
}

#[test]
fn paths_sharing_exactly_90_percent_of_their_words_are_near_identical() {
    let a = dna(1030, 22); // 1,000 words
    let other = |keep: usize| {
        let c = if a[keep] == b'A' { b'C' } else { b'A' };
        [&a[..keep], &[c], &dna(1029 - keep, 23)].concat()
    };
    assert!(near_identical(&a, &other(930))); // 900 of 1,000 shared
    assert!(!near_identical(&a, &other(929)));
    assert!(!near_identical(&a, &other(880)));
    // 850 shared: 85% of a, 90% of a 944-word b. Both sides need 90%.
    let c = if a[880] == b'A' { b'C' } else { b'A' };
    let b = [&a[..880], &[c], &dna(93, 24)].concat();
    assert!(!near_identical(&a, &b) && !near_identical(&b, &a));
}
