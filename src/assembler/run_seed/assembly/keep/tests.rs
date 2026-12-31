//! The alternative-haplotype rule at its exact limits (output lock, audit B).
use super::alternative;

fn dna(len: usize, mut seed: u64) -> Vec<u8> {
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
fn an_unrelated_alternative_needs_500_letters() {
    let primary = dna(2000, 1);
    let kept = |len: usize| alternative(&[(dna(len, 2), 7)], &primary).map(|(s, n)| (s.len(), n));
    assert_eq!(kept(500), Some((500, 7)));
    assert_eq!(kept(499), None);
}

#[test]
fn an_alternative_sharing_a_tenth_of_its_words_is_still_distinct() {
    // 200 of the alternative's 2,000 words come from the primary: 10%.
    let primary = dna(2000, 1);
    let mut alt = dna(2030, 3);
    alt[..230].copy_from_slice(&primary[..230]);
    assert!(alternative(&[(alt.clone(), 1)], &primary).is_some());
    alt[..231].copy_from_slice(&primary[..231]);
    assert!(alternative(&[(alt, 1)], &primary).is_none());
}
