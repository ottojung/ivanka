//! Residual contigs join the haplotype-pair reservoir after the ranked
//! originals. Their support was measured on the residual read set, so they
//! never displace an original entry by a mixed count.
#[cfg(feature = "haplotype-owner-experiment")]
use super::{duplicate, rolling_canonical_kmers, HashSet};

#[cfg(not(feature = "haplotype-owner-experiment"))]
pub(in super::super) fn extend(pool: Vec<Vec<u8>>, _extra: &[Vec<u8>]) -> Vec<Vec<u8>> {
    pool
}

#[cfg(feature = "haplotype-owner-experiment")]
pub(in super::super) fn extend(mut pool: Vec<Vec<u8>>, extra: &[Vec<u8>]) -> Vec<Vec<u8>> {
    let mut words: Vec<HashSet<u64>> = pool
        .iter()
        .map(|seq| rolling_canonical_kmers(seq).collect())
        .collect();
    for seq in extra {
        if pool.len() == 15 {
            break;
        }
        if seq.len() < 500 {
            continue;
        }
        let keys: HashSet<_> = rolling_canonical_kmers(seq).collect();
        if words.iter().any(|word| duplicate(&keys, word)) {
            continue;
        }
        words.push(keys);
        pool.push(seq.clone());
    }
    pool
}
