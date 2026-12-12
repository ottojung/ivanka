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

fn mutate(mut seq: Vec<u8>, at: usize) -> Vec<u8> {
    seq[at] = if seq[at] == b'A' { b'C' } else { b'A' };
    seq
}

#[test]
fn near_copy_of_final_primary_is_excluded() {
    // The final primary alternate is appended after selection, so it must be
    // passed explicitly; a one-base near copy exceeds the 0.95 bound.
    let (primary, final_primary) = (seq(11, 4000), seq(12, 4000));
    let mut out = vec![(mutate(final_primary.clone(), 2000), 9)];
    collect_late(&[primary], &[], Some(&(final_primary, 5)), &mut out);
    assert!(out.is_empty(), "near-copy of the final primary");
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
    collect_late(&[seq(4, 1000)], &[], None, &mut out);
    assert_eq!(out.len(), 2, "at most two late variants");
    assert_eq!(out[0], (a, 30), "canonical dedup keeps max support");
    assert_eq!(out[1], (b, 20));
}

#[test]
fn late_family_drops_copies_of_emitted_and_ordinary_contigs() {
    let (emitted, ordinary, late) = (seq(5, 1000), seq(6, 1000), seq(7, 1000));
    let mut out = vec![(emitted.clone(), 9)];
    collect_late(&[emitted], &[], None, &mut out);
    assert!(out.is_empty());
    let mut out = vec![(ordinary.clone(), 9)];
    collect_late(&[], &[ordinary], None, &mut out);
    assert!(out.is_empty());
    let mut out = vec![(late.clone(), 9)];
    collect_late(&[], &[], None, &mut out);
    assert_eq!(out, vec![(late, 9)]);
}
