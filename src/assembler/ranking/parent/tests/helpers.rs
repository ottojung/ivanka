use super::*;

pub(super) fn path(seed: u64, len: usize) -> Vec<u8> {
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

pub(super) fn sampled(seq: &[u8]) -> HashMap<u64, u32> {
    seq.windows(K)
        .filter_map(canonical_kmer)
        .map(|k| (k, 10))
        .collect()
}

pub(super) fn near_child(seed: u64, shared: usize) -> (Vec<u8>, Vec<u8>) {
    let parent = path(seed, 600);
    let mut child = parent[..shared].to_vec();
    child.extend(path(seed ^ 1, 600 - shared));
    (parent, child)
}

pub(super) fn cover(seq: &[u8], parents: &[&[u8]]) -> usize {
    let union = parents
        .iter()
        .flat_map(|p| p.windows(K).filter_map(canonical_kmer))
        .collect::<HashSet<_>>();
    seq.windows(K)
        .filter_map(canonical_kmer)
        .filter(|k| union.contains(k))
        .count()
}
