use super::{rolling_canonical_kmers, HashSet};

pub(super) struct Measure {
    pub(super) union: usize,
    pub(super) per_max: usize,
    pub(super) unique: HashSet<u64>,
    pub(super) sets: Vec<HashSet<u64>>,
}

pub(super) fn measure(seq: &[u8], retained: &[Vec<u8>]) -> Measure {
    let sets = retained
        .iter()
        .map(|c| rolling_canonical_kmers(c).collect::<HashSet<_>>())
        .collect::<Vec<_>>();
    let kmers = rolling_canonical_kmers(seq).collect::<Vec<_>>();
    let union = kmers
        .iter()
        .filter(|k| sets.iter().any(|s| s.contains(k)))
        .count();
    let per_max = sets
        .iter()
        .map(|s| kmers.iter().filter(|k| s.contains(k)).count())
        .max()
        .unwrap_or(0);
    let unique = kmers.iter().copied().collect();
    Measure {
        union,
        per_max,
        unique,
        sets,
    }
}
