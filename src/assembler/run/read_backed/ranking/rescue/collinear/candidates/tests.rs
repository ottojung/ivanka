use super::pairs;

fn random(n: usize, mut state: u64) -> Vec<u8> {
    (0..n)
        .map(|_| {
            state = state.wrapping_mul(6364136223846793005).wrapping_add(1);
            b"ACGT"[(state >> 62) as usize]
        })
        .collect()
}

#[test]
fn each_pair_of_paths_is_offered_once() {
    // Two strains 5% apart; the long path joins them end to end.
    let a = random(1000, 7);
    let mut b = a.clone();
    for i in (10..b.len()).step_by(20) {
        b[i] = if b[i] == b'A' { b'C' } else { b'A' };
    }
    let base = [a.clone(), b.clone()].concat();
    let seqs = vec![base, a, b];
    // Half of the pairs sit on the long path and strain a, half on it and strain b.
    let masks: Vec<u16> = [0b011u16; 50]
        .iter()
        .chain(&[0b101u16; 50])
        .copied()
        .collect();
    let found: Vec<_> = pairs(&seqs, &[false, true, true], &masks)
        .iter()
        .map(|&(x, y, _)| (x, y))
        .collect();
    assert_eq!(found, vec![(1, 2)]);
}
