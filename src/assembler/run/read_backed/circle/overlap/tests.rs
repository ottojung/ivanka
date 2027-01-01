//! The closed-path overlap search's limit at half the length (output lock, beta.1 sample).
use super::length;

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
fn the_overlap_is_searched_up_to_half_the_length() {
    // 800 letters whose first and last 350 are the same.
    let mut seq = dna(800, 31);
    let head = seq[..350].to_vec();
    seq[450..].copy_from_slice(&head);
    assert_eq!(length(&seq, 256, 512), Some(350));
    // 600 letters with a 250-letter period: the 350-letter overlap is past half.
    let unit = dna(250, 32);
    let periodic: Vec<u8> = (0..600).map(|i| unit[i % 250]).collect();
    assert_eq!(length(&periodic, 256, 512), None);
}
