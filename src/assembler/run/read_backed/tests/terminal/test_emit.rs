use super::{from_sequences, output};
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
#[test]
fn secondary_trimmed_slice_removes_unsupported_prefix() {
    let p = bases(350, 11);
    let m = bases(1800, 23);
    let t = bases(350, 37);
    let c = [p.clone(), m.clone(), p.clone(), t.clone()].concat();
    let o = p.len() + m.len();
    let l = p.len();
    let r = from_sequences(vec![
        c[o - 60..o + 60].to_vec(),
        c[o + l - 60..o + l + 60].to_vec(),
    ]);
    let trimmed = output::trimmed_slice(&c, &r);
    assert_eq!(trimmed.len(), c.len() - l);
    assert_eq!(trimmed, &c[l..]);
}
#[test]
fn secondary_trimmed_slice_preserves_supported_junction() {
    let p = bases(350, 11);
    let m = bases(1800, 23);
    let t = bases(350, 37);
    let c = [p.clone(), m.clone(), p.clone(), t.clone()].concat();
    let o = p.len() + m.len();
    let l = p.len();
    let r = from_sequences(vec![
        c[l - 60..l + 60].to_vec(),
        c[o - 60..o + 60].to_vec(),
        c[o + l - 60..o + l + 60].to_vec(),
    ]);
    assert_eq!(output::trimmed_slice(&c, &r).len(), c.len());
}
