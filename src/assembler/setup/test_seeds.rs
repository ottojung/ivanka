use super::seeds::balanced_seed_candidates;
use super::{FastMap, SeedCounts};
#[test]
fn seed_search_spreads_depth_buckets_deterministically() {
    let mut counts = FastMap::default();
    for i in 0..40u64 {
        counts.insert(i + 1000, 8000);
        counts.insert(i + 2000, 90);
        counts.insert(i + 3000, 32);
    }
    counts.insert(7, 14);
    let seeds = SeedCounts {
        counts,
        floor: 15,
        typical: 0,
    };
    let selected = balanced_seed_candidates(&seeds);
    assert_eq!(selected.len(), 120);
    let early = selected
        .iter()
        .take(12)
        .map(|(_, c)| *c)
        .collect::<Vec<_>>();
    for expected in [8000, 90, 32] {
        assert_eq!(early.iter().filter(|c| **c == expected).count(), 4);
    }
    assert!(!selected.iter().any(|(k, _)| *k == 7));
    assert_eq!(selected, balanced_seed_candidates(&seeds));
}

#[test]
fn a_thin_sample_seeds_from_its_own_floor() {
    let counts = FastMap::from_iter([(1, 5), (2, 4), (3, 9)]);
    let seeds = SeedCounts {
        counts,
        floor: 5,
        typical: 0,
    };
    let mut keys = balanced_seed_candidates(&seeds)
        .into_iter()
        .map(|(k, _)| k)
        .collect::<Vec<_>>();
    keys.sort_unstable();
    assert_eq!(keys, [1, 3]);
}
