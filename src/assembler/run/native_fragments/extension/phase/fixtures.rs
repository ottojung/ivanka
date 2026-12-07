use super::{rc, Reads};

pub(super) fn sequence(len: usize, seed: u64) -> Vec<u8> {
    let mut state = seed;
    (0..len)
        .map(|_| {
            state = state
                .wrapping_mul(6_364_136_223_846_793_005)
                .wrapping_add(1_442_695_040_888_963_407);
            b"ACGT"[(state >> 33) as usize % 4]
        })
        .collect()
}

pub(super) fn alt(base: u8) -> u8 {
    if base == b'A' {
        b'C'
    } else {
        b'A'
    }
}

pub(super) fn empty() -> Reads {
    Reads {
        seqs: Vec::new(),
        index: Default::default(),
        seed_counts: Default::default(),
        max_read_len: 60,
        overlength_rejections: Default::default(),
        overhang_cache: Default::default(),
    }
}

/// Five distinct pairs per 60-base window so every candidate 31-mer clears the
/// extension floor (min count >= 15 and >= 1% of all pairs).
pub(super) fn cover(data: &mut Reads, seq: &[u8]) {
    for pos in 0..=seq.len().saturating_sub(60) {
        for n in 0..5 {
            let read = seq[pos..pos + 60].to_vec();
            let mate = sequence(60, 9000 + (pos * 7 + n) as u64);
            data.seqs
                .extend([read.clone(), rc(&read), mate.clone(), rc(&mate)]);
        }
    }
}

pub(super) fn bridge(data: &mut Reads, old: &[u8], tail: &[u8]) {
    for n in 0..20 {
        let a = old[old.len() - 60..].to_vec();
        let mut b = tail[..60].to_vec();
        b[n % 60] = alt(b[n % 60]);
        data.seqs.extend([a.clone(), rc(&a), b.clone(), rc(&b)]);
    }
}
