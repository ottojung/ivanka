use super::Reads;
use std::collections::HashSet;

mod clonal;
mod cover;
mod default_off;
mod indep;
mod recycle_admit;
mod recycle_refuse;
mod refill_gate;
mod shuffle;

pub(super) fn truth(seed: u64, len: usize) -> Vec<u8> {
    let mut x = seed;
    (0..len)
        .map(|_| {
            x = x
                .wrapping_mul(6364136223846793005)
                .wrapping_add(1442695040888963407);
            b"ACGT"[((x >> 33) & 3) as usize]
        })
        .collect()
}

pub(super) fn reads(seqs: Vec<Vec<u8>>) -> Reads {
    Reads {
        seqs,
        index: Default::default(),
        seed_counts: Default::default(),
        max_read_len: 150,
        overlength_rejections: Default::default(),
        overhang_cache: Default::default(),
        molecules: Vec::new(),
        molecule_umis: Vec::new(),
    }
}

pub(super) fn pair(a: &[u8], b: &[u8]) -> [Vec<u8>; 4] {
    let (reverse_a, reverse_b) = (super::rc(a), super::rc(b));
    [a.to_vec(), reverse_a, b.to_vec(), reverse_b]
}

pub(super) fn run(
    contig: &[u8],
    candidates: &[(Vec<u8>, usize)],
    reads: &Reads,
    mas: bool,
) -> Vec<Vec<u8>> {
    let mut contigs = vec![contig.to_vec()];
    let mut represented = HashSet::new();
    super::represent::cover(&mut represented, contig);
    super::verified(&mut contigs, &mut represented, candidates, reads, mas);
    contigs
}
