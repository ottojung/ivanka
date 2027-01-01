//! The SNV alternative's read floor at its exact value (output lock, beta.1 sample).
use super::{supported_snv_alternative, FastMap};

#[test]
fn an_alternative_needs_exactly_50_supporting_reads() {
    let mut x = 29u64;
    let old: Vec<u8> = (0..200)
        .map(|_| {
            x = x
                .wrapping_mul(6364136223846793005)
                .wrapping_add(1442695040888963407);
            b"ACGT"[(x >> 33) as usize % 4]
        })
        .collect();
    let mut seq = old.clone();
    seq[100] = if old[100] == b'A' { b'C' } else { b'A' };
    let canonical = crate::assembler::ranking::canonical_kmer;
    let sampled: FastMap<u64, u32> = seq[70..131]
        .windows(31)
        .filter_map(canonical)
        .map(|k| (k, 5))
        .collect();
    let supported = |n| {
        supported_snv_alternative(
            &seq,
            n,
            std::slice::from_ref(&old),
            &[10],
            &sampled,
            canonical,
        )
    };
    assert!(supported(50) && !supported(49));
}
