use super::extend::extend;

mod append;
mod order;

fn dna(mut x: u64, len: usize) -> Vec<u8> {
    (0..len)
        .map(|_| {
            x ^= x << 13;
            x ^= x >> 7;
            x ^= x << 17;
            b"ACGT"[(x & 3) as usize]
        })
        .collect()
}

fn chimera(a: &[u8], b: &[u8], cut: usize) -> Vec<u8> {
    [&a[..cut], &b[cut..]].concat()
}

fn pair(seqs: &[Vec<u8>], a: usize, b: usize) -> Vec<(String, Vec<u8>)> {
    vec![
        (format!(">member_{a}"), seqs[a].clone()),
        (format!(">member_{b}"), seqs[b].clone()),
    ]
}
