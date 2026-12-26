use super::{canonical_kmer, rolling_canonical_kmers, FastMap, Kept};

pub(super) fn dna(mut x: u64, len: usize) -> Vec<u8> {
    (0..len)
        .map(|_| {
            x ^= x << 13;
            x ^= x >> 7;
            x ^= x << 17;
            b"ACGT"[(x & 3) as usize]
        })
        .collect()
}

pub(super) type Depth = Box<dyn Fn(&[u8]) -> u32>;

/// Read depth of a window: every 31-mer of each sequence at its count,
/// either strand, later parts overriding earlier ones; absent windows 0.
pub(super) fn depth(parts: &[(&[u8], u32)]) -> Depth {
    let mut reads = FastMap::default();
    for &(seq, n) in parts {
        reads.extend(rolling_canonical_kmers(seq).map(|k| (k, n)));
    }
    Box::new(move |word| {
        canonical_kmer(word)
            .and_then(|k| reads.get(&k).copied())
            .unwrap_or(0)
    })
}

pub(super) fn kept(contigs: &[(&[u8], usize)]) -> Kept {
    let mut kept = Kept::default();
    for &(seq, support) in contigs {
        kept.push(seq.to_vec(), support, false);
    }
    kept
}
