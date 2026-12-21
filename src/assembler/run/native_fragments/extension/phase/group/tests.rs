use super::build::Combined;
use super::rolling_canonical_kmers;

/// Deterministic pseudo-random DNA, one byte per position.
fn sequence(len: usize, seed: u64) -> Vec<u8> {
    let mut state = seed;
    (0..len)
        .map(|_| {
            state = state
                .wrapping_mul(6_364_136_223_846_793_005)
                .wrapping_add(1_442_695_040_888_963_407);
            b"ACGT"[(state >> 33) as usize % 4]
        })
        .collect()
}

/// The packed head stores a flat start and a run length in 16 bits each.
/// A start above `u16::MAX` must still resolve to the exact occurrences.
#[test]
fn flat_starts_past_u16_keep_exact_occurrences() {
    let contigs: Vec<Vec<u8>> = (0..200).map(|i| sequence(600, 1000 + i)).collect();
    let refs: Vec<&[u8]> = contigs.iter().map(Vec::as_slice).collect();
    let combined = Combined::new(&refs);
    for (sid, seq) in refs.iter().enumerate() {
        let kmer = rolling_canonical_kmers(seq).next().expect("a 31-mer");
        let packed = ((sid as u32) << 24) as u64;
        assert!(
            combined.get(kmer).contains(&(packed as u32)),
            "contig {sid} position 0 lost"
        );
    }
}

/// Several occurrences of one k-mer share one head and must all be returned.
#[test]
fn shared_kmer_returns_every_occurrence() {
    let a = sequence(600, 7);
    let shared = [a[..100].to_vec(), sequence(100, 11)].concat();
    let refs: [&[u8]; 3] = [&a, &a, &shared];
    let combined = Combined::new(&refs);
    let kmer = rolling_canonical_kmers(&a).next().expect("a 31-mer");
    let found = combined.get(kmer);
    assert!(found.contains(&0), "first contig missing: {found:?}");
    assert!(
        found.contains(&((1u32) << 24)),
        "second contig missing: {found:?}"
    );
}
