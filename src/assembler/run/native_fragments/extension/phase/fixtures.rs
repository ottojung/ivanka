pub(super) fn sequence(len: usize, seed: u64) -> Vec<u8> {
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

fn rotated(base: u8) -> u8 {
    match base {
        b'A' => b'C',
        b'C' => b'G',
        b'G' => b'T',
        _ => b'A',
    }
}

/// Divergent haplotype: identical 40-base blocks alternate with blocks in
/// which every base differs, so exact anchors survive but dirty mates are
/// unmistakable -- the shape of the sealed equal-strain switch.
pub(super) fn clustered(seq: &[u8]) -> Vec<u8> {
    seq.iter()
        .enumerate()
        .map(|(p, &b)| if (p / 40) % 2 == 1 { rotated(b) } else { b })
        .collect()
}

/// Related haplotype at 10% uniform divergence: crossing pairs mismatch
/// mildly on one side only, below the dirty floor.
pub(super) fn related(seq: &[u8]) -> Vec<u8> {
    seq.iter()
        .enumerate()
        .map(|(p, &b)| if p % 10 == 5 { rotated(b) } else { b })
        .collect()
}

pub(super) fn genomes() -> (Vec<u8>, Vec<u8>, Vec<u8>) {
    let a = sequence(2400, 42);
    let b = clustered(&a);
    let r = related(&a);
    (a, b, r)
}
