use super::Owners;

fn strand(seed: u64, len: usize) -> Vec<u8> {
    let mut state = seed;
    (0..len)
        .map(|_| {
            state = state
                .wrapping_mul(6_364_136_223_846_793_005)
                .wrapping_add(1_442_695_040_888_963_407);
            b"ACGT"[((state >> 33) & 3) as usize]
        })
        .collect()
}

fn joined(blocks: &[(u64, usize)]) -> Vec<u8> {
    blocks
        .iter()
        .flat_map(|&(seed, len)| strand(seed, len))
        .collect()
}

#[test]
fn compensated_exchange_is_admitted() {
    let seqs = vec![
        joined(&[(1, 500), (7, 300), (1, 500)]),
        joined(&[(1, 500), (11, 400), (1, 500)]),
        joined(&[(1, 500), (13, 400), (1, 500)]),
    ];
    assert!(Owners::new(&seqs).exchange(1, 2));
}

#[test]
fn uncompensated_exchange_is_rejected() {
    let seqs = vec![
        joined(&[(1, 500), (7, 300), (1, 500)]),
        joined(&[(1, 500), (11, 100), (1, 500)]),
        joined(&[(1, 500), (13, 100), (1, 500)]),
    ];
    assert!(!Owners::new(&seqs).exchange(1, 2));
}

#[test]
fn one_strong_path_does_not_pay_for_the_other() {
    // Pooled gain is large, but the second incoming contig adds nothing.
    let seqs = vec![
        joined(&[(1, 500), (7, 300), (1, 500)]),
        joined(&[(1, 500), (11, 500), (13, 500), (1, 500)]),
        joined(&[(1, 500), (1, 500)]),
    ];
    assert!(!Owners::new(&seqs).exchange(1, 2));
}
