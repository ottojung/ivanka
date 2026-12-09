use super::*;
mod test_emit;
mod test_header;
mod test_repeat;
mod test_tolerance;
mod test_tolerance_controls;
mod test_trim;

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

fn terminal_copy() -> (Vec<u8>, usize, usize) {
    let p = bases(350, 11);
    let m = bases(1800, 23);
    let t = bases(350, 37);
    ([p.clone(), m, p, t].concat(), 350, 2150)
}

fn internal_support(c: &[u8], l: usize, o: usize) -> Vec<Vec<u8>> {
    vec![
        c[o - 60..o + 60].to_vec(),
        c[o + l - 60..o + l + 60].to_vec(),
    ]
}

fn trim_with(c: &[u8], reads: Vec<Vec<u8>>) -> usize {
    circle::terminal_prefix_trim(c, &from_sequences(reads))
}
