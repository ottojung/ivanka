use super::{count_sampled_seed_kmers, sampled, solid, thin, HashMap, SeedCounts, SOLID};

/// Only a whole sample (`thin`) may lower the floor, and only when no k-mer
/// reaches SOLID, so every deeper sample keeps exactly its former seeds.
pub(in super::super) fn collect(seqs: &[Vec<u8>], audit: bool, thin: bool) -> SeedCounts {
    let counts = if audit { all(seqs) } else { solid::count(seqs) };
    if !audit && thin && counts.is_empty() {
        return SeedCounts {
            counts: thin::count(seqs),
            floor: thin::FLOOR,
        };
    }
    SeedCounts {
        counts,
        floor: SOLID,
    }
}

fn all(seqs: &[Vec<u8>]) -> HashMap<u64, u32> {
    let mut counts = HashMap::new();
    for read in sampled(seqs) {
        count_sampled_seed_kmers(read, &mut counts);
    }
    counts
}
