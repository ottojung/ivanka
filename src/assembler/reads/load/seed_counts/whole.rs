use super::{count_sampled_seed_kmers, sampled, solid, thin, FastMap, SeedCounts, SOLID};

/// Only a whole sample (`thin`) may lower the floor, and only when no k-mer
/// reaches SOLID, so every deeper sample keeps exactly its former seeds.
/// A sample where no k-mer reaches even that floor (about 5-fold depth with
/// two-strain diversity) takes the last floor, since it would otherwise give
/// no seed and no contig at all.
/// The audit keeps every count, so it lowers the floor on the same samples.
pub(in super::super) fn collect(seqs: &[Vec<u8>], audit: bool, whole_sample: bool) -> SeedCounts {
    let counts = if audit {
        all(seqs)
    } else {
        solid::count(seqs, SOLID)
    };
    if whole_sample && !counts.values().any(|&n| n >= SOLID) {
        let counts = if audit {
            counts
        } else {
            solid::count(seqs, thin::FLOOR)
        };
        if counts.values().any(|&n| n >= thin::FLOOR) {
            let floor = thin::FLOOR;
            return SeedCounts { counts, floor };
        }
        let counts = if audit {
            counts
        } else {
            solid::count(seqs, thin::LAST)
        };
        let floor = thin::LAST;
        return SeedCounts { counts, floor };
    }
    SeedCounts {
        counts,
        floor: SOLID,
    }
}

fn all(seqs: &[Vec<u8>]) -> FastMap<u64, u32> {
    let mut counts = FastMap::default();
    for read in sampled(seqs) {
        count_sampled_seed_kmers(read, &mut counts);
    }
    counts
}
