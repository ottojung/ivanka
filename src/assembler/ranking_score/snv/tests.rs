use super::*;
#[test]
fn unsupported_single_base_errors_are_not_preserved() {
    let original = vec![b'A'; 200];
    let mut changed = original.clone();
    changed[100] = b'C';
    let mut counts = FastMap::default();
    counts.insert(42, 100);
    let encode = |s: &[u8]| Some(s.iter().map(|b| *b as u64).sum::<u64>());
    assert!(!supported_snv_alternative(
        &changed,
        1,
        std::slice::from_ref(&original),
        &[200],
        &counts,
        encode
    ));
    assert!(!supported_snv_alternative(
        &changed,
        150,
        &[original],
        &[200],
        &FastMap::default(),
        encode
    ));
}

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
    let supported =
        |n| supported_snv_alternative(&seq, n, &[old.clone()], &[10], &sampled, canonical);
    assert!(supported(50) && !supported(49));
}
