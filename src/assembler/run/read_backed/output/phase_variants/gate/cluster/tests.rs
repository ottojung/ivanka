use super::several;

/// A deterministic pseudo-random sequence, so k-mers do not repeat.
fn seq(seed: u64, len: usize) -> Vec<u8> {
    let mut state = seed.wrapping_mul(6364136223846793005).wrapping_add(1);
    (0..len)
        .map(|_| {
            state = state
                .wrapping_mul(6364136223846793005)
                .wrapping_add(1442695040888963407);
            b"ACGT"[(state >> 62) as usize]
        })
        .collect()
}

fn entries(seqs: &[Vec<u8>]) -> Vec<(String, Vec<u8>)> {
    seqs.iter().map(|s| (">c".to_string(), s.clone())).collect()
}

#[test]
fn a_fragment_is_not_a_second_haplotype() {
    let a = seq(1, 2000);
    let fragment = a[..1800].to_vec();
    assert!(!several(&entries(&[a, fragment]), &[]));
}

#[test]
fn two_diverged_full_contigs_are_two_haplotypes() {
    let a = seq(2, 2000);
    let b = seq(3, 2000);
    assert!(several(&entries(&[a, b]), &[]));
}

#[test]
fn a_chain_of_half_overlaps_is_one_haplotype() {
    let (p, q, r, s) = (seq(4, 1000), seq(5, 1400), seq(6, 1400), seq(7, 1000));
    let mut a = p;
    a.extend_from_slice(&q);
    let mut b = q;
    b.extend_from_slice(&r);
    let mut c = r;
    c.extend_from_slice(&s);
    assert!(!several(&entries(&[a, b, c]), &[]));
}
