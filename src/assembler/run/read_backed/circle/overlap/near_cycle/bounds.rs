//! The near-cycle period search at its exact limits (output lock, audit B).
use super::period::period;

/// 4,000 random letters with copies of the first 256 at `offsets`.
fn copies(offsets: &[usize]) -> Vec<u8> {
    let mut x = 77u64;
    let mut s: Vec<u8> = (0..4000)
        .map(|_| {
            x = x
                .wrapping_mul(6364136223846793005)
                .wrapping_add(1442695040888963407);
            b"ACGT"[(x >> 33) as usize % 4]
        })
        .collect();
    let prefix = s[..256].to_vec();
    for &o in offsets {
        s[o..o + 256].copy_from_slice(&prefix);
    }
    s
}

#[test]
fn the_period_is_a_prefix_copy_from_2500_to_512_before_the_end() {
    assert_eq!(period(&copies(&[2500])), Some(2500));
    assert_eq!(period(&copies(&[2499])), None);
    // A second copy within the last 512 letters is not looked at.
    assert_eq!(period(&copies(&[2600, 3600])), Some(2600));
    assert_eq!(period(&copies(&[2600, 3400])), None);
    // The last start searched is 513 letters before the end.
    assert_eq!(period(&copies(&[2600, 3487])), None);
    assert_eq!(period(&copies(&[2600, 3488])), Some(2600));
}
