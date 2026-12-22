mod classifier;
#[cfg(feature = "umi-independent-assigned-denominator-experiment")]
mod molecule_support;
#[cfg(feature = "independent-pair-prefix-experiment")]
mod pair_prefix_tests;
#[cfg(feature = "independent-pair-prefix-tolerant-experiment")]
mod pair_prefix_tolerant_tests;
#[cfg(feature = "independent-pair-prefix-experiment")]
mod sealed_endpoint_aggregate;
#[cfg(feature = "independent-pair-prefix-experiment")]
mod sealed_endpoint_rows;

#[cfg(feature = "independent-pair-prefix-experiment")]
pub(super) use super::pair_prefix;
pub(super) use super::{classify::classify, counts, Index, Reads};
#[cfg(feature = "umi-independent-assigned-denominator-experiment")]
pub(super) use super::{classify::molecule_support, molecule};

fn reads(seqs: Vec<Vec<u8>>, molecules: Vec<u32>) -> Reads {
    Reads {
        seqs,
        index: Default::default(),
        seed_counts: Default::default(),
        max_read_len: 0,
        overlength_rejections: Default::default(),
        overhang_cache: Default::default(),
        molecules,
        molecule_umis: Vec::new(),
    }
}

/// Deterministic non-repetitive contig, so every 31-mer has one origin.
fn contig(len: usize, salt: u64) -> Vec<u8> {
    let mut x = 0x2545_f491_4f6c_dd1du64 ^ salt;
    (0..len)
        .map(|_| {
            x ^= x << 13;
            x ^= x >> 7;
            x ^= x << 17;
            b"ACGT"[(x % 4) as usize]
        })
        .collect()
}

fn pair(contig: &[u8], left: usize, right: usize) -> Vec<Vec<u8>> {
    vec![
        contig[left..left + 70].to_vec(),
        contig[left + 1..left + 71].to_vec(),
        contig[right..right + 70].to_vec(),
        contig[right + 1..right + 71].to_vec(),
    ]
}
