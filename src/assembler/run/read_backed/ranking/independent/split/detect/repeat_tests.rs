//! The flank-repeat limit at its exact value (output lock, beta.1 sample).
use super::repeated;

#[test]
fn flanks_sharing_exactly_half_the_shorter_one_s_words_repeat() {
    let mut x = 61u64;
    let mut dna = |n: usize| -> Vec<u8> {
        (0..n)
            .map(|_| {
                x = x
                    .wrapping_mul(6364136223846793005)
                    .wrapping_add(1442695040888963407);
                b"ACGT"[(x >> 33) as usize % 4]
            })
            .collect()
    };
    let short = dna(130); // 100 words
    let (pad, long_tail) = (if short[80] == b'A' { b'C' } else { b'A' }, dna(400));
    let sharing = |n: usize| [&short[..n], &[pad], &long_tail[..]].concat();
    assert!(repeated(&short, &sharing(80))); // 50 of 100 words
    assert!(!repeated(&short, &sharing(79)));
}
