use super::ranking::{select_supported_contigs, select_supported_contigs_with_kmers};
#[cfg(any(feature = "u-shadow-experiment", feature = "pair-explained-experiment"))]
pub(super) use super::reads::rc;
use super::{ranking, reads::K};

mod alternatives;
mod cap;
mod coverage;
mod end_snv;
mod end_snv_negatives;
#[cfg(feature = "u-shadow-experiment")]
mod pair_shadow;
#[cfg(feature = "pair-explained-experiment")]
mod read_explained;
#[cfg(feature = "pair-explained-experiment")]
mod read_explained_boundary;
#[cfg(feature = "pair-explained-experiment")]
mod read_explained_negatives;

type Pair = (
    Vec<Vec<u8>>,
    Vec<usize>,
    std::collections::HashMap<u64, u32>,
);

fn path(seed: u64, len: usize) -> Vec<u8> {
    let mut x = seed;
    (0..len)
        .map(|_| {
            x ^= x << 13;
            x ^= x >> 7;
            x ^= x << 17;
            b"ACGT"[(x & 3) as usize]
        })
        .collect()
}

fn sampled(seq: &[u8]) -> std::collections::HashMap<u64, u32> {
    seq.windows(K)
        .filter_map(super::ranking::canonical_kmer)
        .map(|k| (k, 10))
        .collect()
}

// Equal-length pair differing only at `pos`, with read sampling of the minor.
fn hamming1(seed: u64, pos: usize, support: [usize; 2]) -> Pair {
    let major = path(seed, 310);
    let mut minor = major.clone();
    minor[pos] = if minor[pos] == b'A' { b'C' } else { b'A' };
    let sampled = sampled(&minor);
    (vec![major, minor], support.to_vec(), sampled)
}
