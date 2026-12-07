use super::bridge::junction_ok;
#[rustfmt::skip]
fn rc(seq: &[u8]) -> Vec<u8> {
    let mut r = seq.to_vec(); r.reverse();
    for b in &mut r { *b = match *b { b'A'=>b'T', b'C'=>b'G', b'G'=>b'C', b'T'=>b'A', x=>x }; } r
}
fn pair(r: &[u8], m: &[u8]) -> Vec<Vec<u8>> {
    vec![r.to_vec(), rc(r), m.to_vec(), rc(m)]
}
#[rustfmt::skip]
fn seqs(mut pairs: Vec<Vec<Vec<u8>>>) -> Vec<Vec<u8>> { let mut s = Vec::new(); for p in pairs.drain(..) { s.extend(p); } s }
#[rustfmt::skip]
fn seq(n: usize, off: usize) -> Vec<u8> {
    let mut x = (off as u64) + 1;
    (0..n).map(|_| { x = x.wrapping_mul(6364136223846793005).wrapping_add(1); b"ACGT"[((x >> 33) % 4) as usize] }).collect()
}
#[test] #[rustfmt::skip]
fn bridged_extension_kept() {
    let full = seq(800, 0);
    let mut ps = Vec::new();
    for off in 0..10 { let start = 500 + off * 5; ps.push(pair(&full[start..(start + 150).min(full.len())], &full[start.saturating_sub(50)..start + 50])); }
    assert!(junction_ok(&seqs(ps), &full, 600));
}
#[test] #[rustfmt::skip]
fn unbridged_chimeric_junction_vetoed() {
    let full = seq(1000, 0);
    let mut ps = Vec::new();
    for off in 0..10 {
        let l = off * 10; ps.push(pair(&full[l..l + 150], &full[l..l + 100]));
        let r = 600 + off * 10; if r + 150 <= full.len() { ps.push(pair(&full[r..r + 150], &full[r..r + 100])); }
    }
    assert!(!junction_ok(&seqs(ps), &full, 600));
}
#[test] #[rustfmt::skip]
fn clonal_uniform_bridge_kept() {
    let full = seq(1100, 1);
    let mut ps = Vec::new();
    for start in (0..full.len().saturating_sub(150)).step_by(20) { let m = start.saturating_sub(30); ps.push(pair(&full[start..start + 150], &full[m..(m + 150).min(full.len())])); }
    assert!(junction_ok(&seqs(ps), &full, 800));
}
