use super::{sampled, solid, visit, FastMap, Sketch};

fn exact(seqs: &[Vec<u8>], floor: u32) -> FastMap<u64, u32> {
    let mut counts = FastMap::default();
    for s in sampled(seqs) {
        visit(s, |k| *counts.entry(k).or_insert(0) += 1);
    }
    counts.retain(|_, n| *n >= floor);
    counts
}

fn sequences(reads: usize, length: usize) -> Vec<Vec<u8>> {
    let mut x = 0x1234_5678_9abc_def0u64;
    (0..reads)
        .map(|_| {
            (0..length)
                .map(|_| {
                    x ^= x << 13;
                    x ^= x >> 7;
                    x ^= x << 17;
                    b"ACGTN"[(x % 5) as usize]
                })
                .collect()
        })
        .collect()
}

#[test]
fn prefilter_preserves_exact_counts_at_every_floor() {
    let seqs = sequences(160, 150);
    for floor in [1u32, 2, 5, 8, 15] {
        assert_eq!(solid::count(&seqs, floor), exact(&seqs, floor));
    }
}

#[test]
fn saturating_filter_never_excludes_a_solid_key_at_any_floor() {
    for floor in 1..=15u32 {
        let mut s = Sketch::new(8 << 20, floor);
        let mut x = 0x9e37_79b9_7f4a_7c15u64;
        for _ in 0..2000 {
            x ^= x << 13;
            x ^= x >> 7;
            x ^= x << 17;
            for _ in 0..floor {
                s.add(x);
            }
            assert!(s.maybe_solid(x));
        }
    }
}
