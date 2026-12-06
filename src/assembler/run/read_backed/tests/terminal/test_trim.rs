use super::{circle, from_sequences};
fn bases(len: usize, seed: u64) -> Vec<u8> {
    let mut s = seed | 1;
    (0..len)
        .map(|_| {
            s = s
                .wrapping_mul(6364136223846793005)
                .wrapping_add(1442695040888963407);
            b"ACGT"[((s >> 33) & 3) as usize]
        })
        .collect()
}
fn fixture() -> (Vec<u8>, usize, usize) {
    let p = bases(350, 11);
    let m = bases(1800, 23);
    let t = bases(350, 37);
    let c = [p.clone(), m.clone(), p.clone(), t.clone()].concat();
    (c, p.len(), p.len() + m.len())
}
#[test]
fn unsupported_terminal_copy_is_trimmed() {
    let (c, l, o) = fixture();
    let r = from_sequences(vec![
        c[o - 60..o + 60].to_vec(),
        c[o + l - 60..o + l + 60].to_vec(),
    ]);
    assert_eq!(circle::terminal_prefix_trim(&c, &r), l);
}
#[test]
fn supported_terminal_junction_is_preserved() {
    let (c, l, o) = fixture();
    let a = c[l - 60..l + 60].to_vec();
    let b = c[o - 60..o + 60].to_vec();
    let d = c[o + l - 60..o + l + 60].to_vec();
    let r = from_sequences(vec![a, b, d]);
    assert_eq!(circle::terminal_prefix_trim(&c, &r), 0);
}
#[test]
fn no_internal_copy_is_preserved() {
    let c = bases(3000, 53);
    let r = from_sequences(vec![c[100..220].to_vec()]);
    assert_eq!(circle::terminal_prefix_trim(&c, &r), 0);
}
#[test]
fn missing_internal_support_is_preserved() {
    let (c, _, _) = fixture();
    let r = from_sequences(vec![c[500..620].to_vec()]);
    assert_eq!(circle::terminal_prefix_trim(&c, &r), 0);
}
