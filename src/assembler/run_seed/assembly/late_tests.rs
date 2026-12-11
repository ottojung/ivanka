use super::late::collect_late;

fn seq(seed: u64, len: usize) -> Vec<u8> {
    let mut x = seed.wrapping_mul(0x9E37_79B9_7F4A_7C15) | 1;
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
fn late_family_is_additive_bounded_and_support_ordered() {
    let (a, b, c) = (seq(1, 1000), seq(2, 1000), seq(3, 1000));
    let mut out = vec![
        (c.clone(), 5),
        (b.clone(), 20),
        (a.clone(), 10),
        (a.clone(), 30),
    ];
    collect_late(&[seq(4, 1000)], &[], &mut out);
    assert_eq!(out.len(), 2, "at most two late variants");
    assert_eq!(out[0], (a, 30), "canonical dedup keeps max support");
    assert_eq!(out[1], (b, 20));
}

#[test]
fn late_family_drops_copies_of_emitted_and_ordinary_contigs() {
    let (emitted, ordinary, late) = (seq(5, 1000), seq(6, 1000), seq(7, 1000));
    let mut out = vec![(emitted.clone(), 9)];
    collect_late(&[emitted], &[], &mut out);
    assert!(out.is_empty());
    let mut out = vec![(ordinary.clone(), 9)];
    collect_late(&[], &[ordinary], &mut out);
    assert!(out.is_empty());
    let mut out = vec![(late.clone(), 9)];
    collect_late(&[], &[], &mut out);
    assert_eq!(out, vec![(late, 9)]);
}
