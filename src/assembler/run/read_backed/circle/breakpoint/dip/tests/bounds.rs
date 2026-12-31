//! The breakpoint dip's repeat window at its exact size (output lock, audit B).
use super::repeat_dip;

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
fn the_repeat_window_is_200_letters() {
    // The 200 letters from 300 hold 170 words: the first 85 repeat (their
    // 115 letters are copied to 700), the last 85 are unique. Half unique
    // is not a repeat dip; a 199-letter window would hold 84 of 169.
    let mut s = dna(1000, 9);
    let copy = s[300..415].to_vec();
    s[700..815].copy_from_slice(&copy);
    assert!(!repeat_dip(&s, 300));
    // One more repeated word tips it.
    let copy = s[300..416].to_vec();
    s[700..816].copy_from_slice(&copy);
    assert!(repeat_dip(&s, 300));
}
