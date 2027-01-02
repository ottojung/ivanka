use super::keep;

pub(super) fn genome(n: usize, seed: u64) -> Vec<u8> {
    let mut x = seed;
    (0..n)
        .map(|_| {
            x = x
                .wrapping_mul(6364136223846793005)
                .wrapping_add(1442695040888963407);
            b"ACGT"[(x >> 62) as usize]
        })
        .collect()
}

/// Placement masks: `n` pairs with each listed bit pattern.
pub(super) fn masks(groups: &[(u64, usize)]) -> Option<Vec<u64>> {
    Some(
        groups
            .iter()
            .flat_map(|&(m, n)| std::iter::repeat_n(m, n))
            .collect(),
    )
}

#[test]
fn a_mosaic_without_pairs_of_its_own_is_dropped() {
    let (p, shared, q) = (genome(3000, 1), genome(300, 2), genome(3000, 3));
    let (r, t) = (genome(3000, 4), genome(3000, 5));
    let a = [&p[..], &shared, &q].concat();
    let b = [&r[..], &shared, &t].concat();
    let mosaic = [&p[..], &shared, &t].concat();
    let artifact = || masks(&[(0b001, 50), (0b010, 50), (0b101, 40), (0b110, 40)]);
    assert_eq!(keep(&[&a, &b, &mosaic], artifact), [true, true, false]);
    // Pairs that place on it alone are a real recombinant's junctions.
    let real = || {
        masks(&[
            (0b001, 50),
            (0b010, 50),
            (0b101, 40),
            (0b110, 40),
            (0b100, 10),
        ])
    };
    assert_eq!(keep(&[&a, &b, &mosaic], real), [true, true, true]);
    // A new junction keeps it without asking for reads.
    let joined = [&p[..], &t].concat();
    assert_eq!(
        keep(&[&a, &b, &joined], || panic!("not asked")),
        [true, true, true]
    );
}
