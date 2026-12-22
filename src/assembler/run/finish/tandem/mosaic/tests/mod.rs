use super::{anchor, chain, index, recombine};
mod chain_tests;
mod exchange;

/// Deterministic pseudo-random DNA, long enough to have unique 31-mers.
/// Each salt starts an independent stream (a plain LCG let nearby salts
/// agree for dozens of bases, which fabricated exact matches).
fn sequence(len: usize, salt: u64) -> Vec<u8> {
    (0..len)
        .map(|i| {
            let mut x = salt
                .wrapping_mul(0x9e37_79b9_7f4a_7c15)
                .wrapping_add(i as u64);
            x = (x ^ (x >> 30)).wrapping_mul(0xbf58_476d_1ce4_e5b9);
            x = (x ^ (x >> 27)).wrapping_mul(0x94d0_49bb_1331_11eb);
            x ^= x >> 31;
            b"ACGT"[(x & 3) as usize]
        })
        .collect()
}
