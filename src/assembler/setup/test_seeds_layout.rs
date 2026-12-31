use super::seeds::balanced_seed_candidates;
use super::{FastMap, SeedCounts};

#[test]
fn seed_selection_is_independent_of_map_layout() {
    // Equal content, deliberately different capacity and insertion order:
    // the hashbrown iteration order differs, the ordered selection must not.
    let entries = (0..300u64)
        .map(|i| (i.wrapping_mul(0x9e37_79b9_7f4a_7c15), (i % 40) as u32))
        .collect::<Vec<_>>();
    let build = |reserve: usize, reverse: bool| {
        let mut counts = FastMap::default();
        counts.reserve(reserve);
        let mut entries = entries.clone();
        if reverse {
            entries.reverse();
        }
        for (key, count) in entries {
            counts.insert(key, count);
        }
        counts
    };
    let (narrow, wide) = (build(0, false), build(4096, true));
    assert_ne!(
        narrow.keys().collect::<Vec<_>>(),
        wide.keys().collect::<Vec<_>>()
    );
    let select = |counts| {
        balanced_seed_candidates(&SeedCounts {
            counts,
            floor: 15,
            typical: 0,
        })
    };
    assert_eq!(select(narrow), select(wide));
}
