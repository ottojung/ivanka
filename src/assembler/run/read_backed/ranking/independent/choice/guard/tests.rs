use super::prefer;

fn sequence(mut x: u64, len: usize) -> Vec<u8> {
    (0..len)
        .map(|_| {
            x = x
                .wrapping_mul(6364136223846793005)
                .wrapping_add(1442695040888963407);
            (*b"ACGT")[(x >> 62) as usize & 3]
        })
        .collect()
}

fn variant(base: &[u8], positions: &[usize]) -> Vec<u8> {
    let mut copy = base.to_vec();
    for &p in positions {
        copy[p] = if copy[p] == b'A' { b'C' } else { b'A' };
    }
    copy
}

fn masks(spec: &[(u16, usize)]) -> Vec<u16> {
    spec.iter()
        .flat_map(|&(mask, count)| std::iter::repeat_n(mask, count))
        .collect()
}

#[test]
fn exclusive_support_without_explanation_is_vetoed() {
    let base = sequence(7, 600);
    let contigs = vec![base.clone(), base.clone(), variant(&base, &[100, 300])];
    let masks = masks(&[(0b010, 9), (0b100, 5)]);
    assert_eq!(prefer(&contigs, &masks, &[true; 3], 0b001, 0, 1), 1);
}

#[test]
fn corroborated_exclusive_support_is_preferred() {
    let base = sequence(11, 600);
    let contigs = vec![base.clone(), base.clone(), variant(&base, &[100, 300])];
    let masks = masks(&[(0b010, 9), (0b100, 12)]);
    assert_eq!(prefer(&contigs, &masks, &[true; 3], 0b001, 0, 1), 2);
}

#[test]
fn unrelated_component_with_more_exclusive_support_is_ignored() {
    let base = sequence(13, 600);
    let contigs = vec![base.clone(), base.clone(), sequence(99, 600)];
    let masks = masks(&[(0b010, 9), (0b100, 20)]);
    assert_eq!(prefer(&contigs, &masks, &[true; 3], 0b001, 0, 1), 1);
}
