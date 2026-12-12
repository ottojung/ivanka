use super::{co_orient, rc};

#[test]
fn reverse_strand_sibling_is_flipped_and_unrelated_kept() {
    let random = |mut x: u64, n: usize| -> Vec<u8> {
        (0..n)
            .map(|_| {
                x ^= x << 13;
                x ^= x >> 7;
                x ^= x << 17;
                b"ACGT"[(x % 4) as usize]
            })
            .collect()
    };
    let a = random(11, 400);
    let mut b = a.clone();
    b[200] = if b[200] == b'A' { b'C' } else { b'A' };
    let other = random(97, 300);
    let entries = vec![
        (">a".to_string(), a.clone()),
        (">b".to_string(), rc(&b)),
        (">c".to_string(), other.clone()),
    ];
    let out = co_orient(&entries);
    assert_eq!(out[1].1, b);
    assert_eq!(out[2].1, other);
    assert_eq!(out[1].0, ">b");
}
