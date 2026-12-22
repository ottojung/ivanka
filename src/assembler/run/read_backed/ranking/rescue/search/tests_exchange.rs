use super::choose;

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
fn exchange_vetoes_replacement_that_drops_owner_content() {
    let seqs = vec![
        joined(&[(1, 500), (7, 300), (1, 500)]),
        joined(&[(1, 500), (11, 100), (1, 500)]),
        joined(&[(1, 500), (13, 100), (1, 500)]),
    ];
    let masks: Vec<u16> = (0..100)
        .map(|i| match i % 5 {
            0..=2 => 6,
            3 => 2,
            _ => 4,
        })
        .collect();
    assert_eq!(choose(&seqs, &[true; 3], &masks), None);
}
