use super::{collapsed, K};
fn pseudo(len: usize, seed: u64) -> Vec<u8> {
    let mut x = seed;
    let mut out = Vec::with_capacity(len);
    for _ in 0..len {
        x = x
            .wrapping_mul(6364136223846793005)
            .wrapping_add(1442695040888963407);
        out.push(b"ACGT"[(x >> 33) as usize % 4]);
    }
    out
}
fn depth_for(len: usize, value: u32) -> Vec<u32> {
    vec![value; len.saturating_sub(K - 1)]
}
#[test]
fn pure_random_uniform_depth_not_collapsed() {
    let seq = pseudo(9000, 7);
    assert!(!collapsed(&seq, &depth_for(seq.len(), 62)));
}
#[test]
fn exact_duplication_single_copy_depth_is_collapsed() {
    let mut seq = pseudo(9000, 11);
    let block: Vec<u8> = seq[0..900].to_vec();
    seq[5000..5900].copy_from_slice(&block);
    assert!(collapsed(&seq, &depth_for(seq.len(), 64)));
}
#[test]
fn true_duplication_double_depth_not_collapsed() {
    let mut seq = pseudo(9000, 13);
    let block: Vec<u8> = seq[0..900].to_vec();
    seq[5000..5900].copy_from_slice(&block);
    let mut dep = depth_for(seq.len(), 60);
    for locus in 0..900 {
        dep[locus] = 120;
        dep[5000 + locus] = 120;
    }
    assert!(!collapsed(&seq, &dep));
}
#[test]
fn short_and_small_never_collapsed() {
    let seq = pseudo(1500, 17);
    assert!(!collapsed(&seq, &depth_for(seq.len(), 64)));
    let mut long = pseudo(9000, 19);
    let block: Vec<u8> = long[0..120].to_vec();
    long[5000..5120].copy_from_slice(&block);
    assert!(!collapsed(&long, &depth_for(long.len(), 64)));
}
