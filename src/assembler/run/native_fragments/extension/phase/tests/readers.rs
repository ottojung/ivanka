use super::{rc, Reads};

fn pair(seqs: &mut Vec<Vec<u8>>, genome: &[u8], start: usize) {
    let first = &genome[start..start + 120];
    let second = rc(&genome[start + 280..start + 400]);
    seqs.extend([first.to_vec(), rc(first), second.clone(), rc(&second)]);
}

fn build(seqs: Vec<Vec<u8>>) -> Reads {
    Reads {
        seqs,
        index: Default::default(),
        seed_counts: Default::default(),
        max_read_len: 120,
        overlength_rejections: Default::default(),
        overhang_cache: Default::default(),
    }
}

/// Tiled proper pairs per genome at the given step (insert ends +400).
pub(super) fn reads(genomes: &[(&[u8], usize)]) -> Reads {
    let mut seqs = Vec::new();
    for &(genome, step) in genomes {
        let mut start = 0;
        while start + 400 <= genome.len() {
            pair(&mut seqs, genome, start);
            start += step;
        }
    }
    build(seqs)
}

/// Pairs at explicit starts only, for low-depth controls.
pub(super) fn sparse(genome: &[u8], starts: &[usize]) -> Reads {
    let mut seqs = Vec::new();
    for &start in starts {
        pair(&mut seqs, genome, start);
    }
    build(seqs)
}

/// Same tiling, but both mates stored forward: no proper spanning pair.
pub(super) fn discordant(genome: &[u8]) -> Reads {
    let mut seqs = Vec::new();
    let mut start = 0;
    while start + 400 <= genome.len() {
        let first = &genome[start..start + 120];
        let second = &genome[start + 280..start + 400];
        seqs.extend([first.to_vec(), rc(first), second.to_vec(), rc(second)]);
        start += 40;
    }
    build(seqs)
}
