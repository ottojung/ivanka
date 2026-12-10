use super::*;

pub(super) fn dna(mut x: u64, len: usize) -> Vec<u8> {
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
fn repeated_union_shadow_is_redundant_but_unique_join_is_not() {
    let a = dna(871, 1600);
    let b = dna(493, 1600);
    let joined = [a.as_slice(), b.as_slice()].concat();
    let repeated = [a.as_slice(), b.as_slice(), a.as_slice()].concat();
    let retained = vec![a, b];
    let (valid, shared, _, _) = overlap(&joined, &retained);
    assert!(shared * 20 < valid * 19);
    let (valid, shared, _, _) = overlap(&repeated, &retained);
    assert!(shared * 20 >= valid * 19);
    let (valid, shared, _, _) = overlap(&super::super::super::reads::rc(&repeated), &retained);
    assert!(shared * 20 >= valid * 19);
}

#[test]
fn repeated_path_with_novel_sequence_is_not_union_shadow() {
    let a = dna(871, 1600);
    let b = dna(493, 1600);
    let novel = dna(1631, 1600);
    let repeated = [a.as_slice(), b.as_slice(), a.as_slice(), novel.as_slice()].concat();
    let (valid, shared, _, _) = overlap(&repeated, &[a, b]);
    assert!(shared * 20 < valid * 19);
}
