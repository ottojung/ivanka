pub(super) use super::prefer;

mod more;

pub(super) fn path(seed: u64, len: usize) -> Vec<u8> {
    let mut x = seed;
    (0..len)
        .map(|_| {
            x ^= x << 13;
            x ^= x >> 7;
            x ^= x << 17;
            b"ACGT"[(x & 3) as usize]
        })
        .collect()
}

pub(super) fn mutate(mut seq: Vec<u8>, positions: &[usize]) -> Vec<u8> {
    for &pos in positions {
        seq[pos] = if seq[pos] == b'A' { b'C' } else { b'A' };
    }
    seq
}

// The s015 decision shape: the greedy choice has co-occurrence support but
// zero exclusive pairs, while a near-identical alternative is exclusively
// supported by original pairs.
#[test]
fn zero_exclusive_near_copy_is_refused_for_supported_alternative() {
    let primary = path(11, 3000);
    let chosen = mutate(path(22, 2000), &[100, 400, 900, 1400, 1800]);
    let alternative = mutate(chosen.clone(), &[700]);
    let contigs = vec![primary, chosen, alternative, path(33, 2000)];
    let mut masks = vec![0b0110; 300];
    masks.extend(vec![0b1010; 100]);
    masks.extend(vec![0b1000; 40]);
    masks.extend(vec![0b0100; 90]);
    let mut selected = vec![1];
    prefer(&mut selected, &contigs, &masks, &[true; 4], 0);
    assert_eq!(selected, vec![2]);
}

#[test]
fn component_with_exclusive_support_is_kept() {
    let contigs = vec![path(1, 2000), path(2, 2000), path(3, 2000)];
    let mut masks = vec![0b010; 120];
    masks.extend(vec![0b011; 300]);
    let mut selected = vec![1];
    prefer(&mut selected, &contigs, &masks, &[true; 3], 0);
    assert_eq!(selected, vec![1]);
}
