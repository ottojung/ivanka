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
fn terminal_extension_reserves_near_identical_end() {
    let long = random(900);
    let short = long[..870].to_vec();
    let ranked = super::rank::ranked_candidates(vec![short, long.clone()], vec![870, 900], 16, 0);
    assert_eq!(ranked[0].1 .0, long);
}

#[test]
fn terminal_suffix_extension_is_reserved() {
    let long = random(900);
    let short = long[30..].to_vec();
    let ranked = super::rank::ranked_candidates(vec![short, long.clone()], vec![870, 900], 16, 0);
    assert_eq!(ranked[0].1 .0, long);
}

#[test]
fn internal_containment_does_not_reserve_span() {
    let long = random(900);
    let short = long[15..885].to_vec();
    let ranked = super::rank::ranked_candidates(vec![short.clone(), long], vec![870, 880], 16, 0);
    assert_eq!(ranked[0].1 .0, short);
}

#[test]
fn less_supported_extension_is_not_reserved() {
    let long = random(900);
    let short = long[..870].to_vec();
    let ranked = super::rank::ranked_candidates(vec![short.clone(), long], vec![880, 870], 16, 0);
    assert_eq!(ranked[0].1 .0, short);
}
