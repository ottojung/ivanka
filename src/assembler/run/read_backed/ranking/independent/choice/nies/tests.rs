use super::Nies;

fn sequence(mut x: u64) -> Vec<u8> {
    (0..600)
        .map(|_| {
            x ^= x << 13;
            x ^= x >> 7;
            x ^= x << 17;
            b"ACGT"[(x & 3) as usize]
        })
        .collect()
}

fn rc(seq: &[u8]) -> Vec<u8> {
    let pair = |b| match b {
        b'A' => b'T',
        b'T' => b'A',
        b'C' => b'G',
        _ => b'C',
    };
    seq.iter().rev().map(|&b| pair(b)).collect()
}

fn support(current: (usize, usize), peer: (usize, usize)) -> Vec<u16> {
    let mut masks = vec![1u16 << current.0; current.1];
    masks.extend(vec![1u16 << peer.0; peer.1]);
    masks
}

#[test]
fn reverse_complement_near_copy_with_more_support_wins() {
    let a = sequence(7);
    let contigs = vec![a.clone(), rc(&a)];
    let masks = support((0, 3), (1, 9));
    assert_eq!(Nies::new(&contigs).prefer(&masks, &[true; 2], 1, 0), 1);
}

#[test]
fn unrelated_or_equal_support_keeps_current() {
    let a = sequence(7);
    let unrelated = vec![a.clone(), sequence(99)];
    let masks = support((0, 3), (1, 9));
    assert_eq!(Nies::new(&unrelated).prefer(&masks, &[true; 2], 1, 0), 0);
    let related = vec![a.clone(), rc(&a)];
    let equal = support((0, 5), (1, 5));
    assert_eq!(Nies::new(&related).prefer(&equal, &[true; 2], 1, 0), 0);
}

#[test]
fn selected_peers_are_ignored() {
    let a = sequence(7);
    let contigs = vec![a.clone(), rc(&a)];
    let masks = support((0, 3), (1, 9));
    assert_eq!(Nies::new(&contigs).prefer(&masks, &[true; 2], 2, 0), 0);
}
