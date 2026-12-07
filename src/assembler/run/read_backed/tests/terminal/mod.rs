use super::*;
mod test_emit;
mod test_header;
mod test_repeat;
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
