fn random(len: usize) -> Vec<u8> {
    let mut x = 0x9e3779b97f4a7c15u64;
    (0..len)
        .map(|_| {
            x ^= x << 13;
            x ^= x >> 7;
            x ^= x << 17;
            b"ACGT"[(x & 3) as usize]
        })
        .collect()
}

#[test]
fn terminal_mosaic_with_large_novel_tail_is_not_reserved() {
    let short = random(870);
    let mut long = short.clone();
    long.extend_from_slice(&random(300));
    let ranked = super::rank::ranked_candidates(vec![short.clone(), long], vec![870, 900], 16, 0);
    assert_eq!(ranked[0].1 .0, short);
}

#[test]
fn mosaic_containing_distinct_haplotypes_is_not_reserved() {
    let a = random(500);
    let b = random(500);
    let mut mosaic = a[100..].to_vec();
    mosaic.extend_from_slice(&b[..400]);
    let ranked =
        super::rank::ranked_candidates(vec![a, b, mosaic.clone()], vec![500, 500, 700], 16, 0);
    assert_ne!(ranked[0].1 .0, mosaic);
}

#[test]
fn better_supported_family_peer_blocks_reservation() {
    let short = random(970);
    let mut long = short.clone();
    long.extend_from_slice(&random(30));
    let peer = long[..990].to_vec();
    let alone = vec![(0, (short.clone(), 970)), (1, (long.clone(), 1000))];
    assert!(super::extension::preferred(&alone, 1));
    let with_peer = vec![
        (0, (short.clone(), 970)),
        (1, (long.clone(), 1000)),
        (2, (peer, 1200)),
    ];
    assert!(!super::extension::preferred(&with_peer, 1));
}
