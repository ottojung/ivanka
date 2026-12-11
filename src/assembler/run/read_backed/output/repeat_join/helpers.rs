use super::{rc, Entry};

pub(crate) fn rand_seq(seed: u64, len: usize) -> Vec<u8> {
    let mut state = seed;
    let bases = b"ACGT";
    (0..len)
        .map(|_| {
            state = state
                .wrapping_mul(6364136223846793005)
                .wrapping_add(1442695040888963407);
            bases[((state >> 33) % 4) as usize]
        })
        .collect()
}

pub(crate) fn mutate(seq: &[u8], seed: u64, every: u64) -> Vec<u8> {
    let mut state = seed;
    let bases = b"ACGT";
    seq.iter()
        .enumerate()
        .map(|(i, b)| {
            state = state
                .wrapping_mul(6364136223846793005)
                .wrapping_add(1442695040888963407);
            if (i as u64).is_multiple_of(every) {
                let pos = bases.iter().position(|x| x == b).unwrap_or(0);
                bases[(pos + 1 + ((state >> 33) % 3) as usize) % 4]
            } else {
                *b
            }
        })
        .collect()
}

pub(crate) fn entry(seq: Vec<u8>) -> Entry {
    (format!(">ivanka len={}", seq.len()), seq)
}

/// Genome with diverged repeat copies at both ends, emitted as its two
/// reverse-complement sides: the facing ends share the repeat.
pub(crate) fn repeat_pair() -> (Vec<u8>, Vec<u8>, usize) {
    let repeat = 560usize;
    let mut genome = rand_seq(7, 9000);
    let ancestor = rand_seq(11, repeat);
    genome[..repeat].copy_from_slice(&mutate(&ancestor, 21, 5));
    genome[9000 - repeat..].copy_from_slice(&mutate(&ancestor, 31, 5));
    (
        rc(&genome[4600..]),
        mutate(&rc(&genome[..4000]), 41, 3),
        repeat,
    )
}
