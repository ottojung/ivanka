use super::{visit_hits, Arena, Layout};
use std::collections::BTreeMap;

fn reads() -> Vec<Vec<u8>> {
    let mut x = 0x2545_f491_4f6c_dd1du64;
    let mut noise = |n: usize| -> Vec<u8> {
        (0..n)
            .map(|_| {
                x ^= x << 13;
                x ^= x >> 7;
                x ^= x << 17;
                b"ACGTN"[(x % 5) as usize]
            })
            .collect()
    };
    vec![
        vec![b'A'; 43],
        noise(251),
        vec![b'A'; 44],
        vec![b'N'; 65],
        noise(251),
        vec![b'T'; 30],
    ]
}

#[test]
fn buffered_build_matches_traversal_order() {
    let reads = reads();
    let arena = Arena::<usize>::build(&reads, Layout::Wide).unwrap();
    let mut expected: BTreeMap<u64, Vec<(u32, u16)>> = BTreeMap::new();
    visit_hits(&reads, |key, hit| {
        expected.entry(key).or_default().push((hit.read, hit.pos));
    });
    assert_eq!(arena.len(), expected.len());
    for (key, hits) in expected {
        let got: Vec<_> = arena.get(&key).unwrap().map(|h| (h.read, h.pos)).collect();
        assert_eq!(got, hits, "key {key}");
    }
}

#[test]
fn layout_does_not_change_bucket_contents() {
    let reads = reads();
    let compact = Arena::<u32>::build(&reads, Layout::Compact(8)).unwrap();
    let wide = Arena::<usize>::build(&reads, Layout::Wide).unwrap();
    assert_eq!(compact.len(), wide.len());
    for key in wide.buckets.keys() {
        let a: Vec<_> = compact.get(key).unwrap().map(|h| (h.read, h.pos)).collect();
        let b: Vec<_> = wide.get(key).unwrap().map(|h| (h.read, h.pos)).collect();
        assert_eq!(a, b, "key {key}");
    }
}
