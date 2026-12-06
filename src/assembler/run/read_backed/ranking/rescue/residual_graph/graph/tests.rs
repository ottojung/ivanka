use super::{canonical, rc};
#[test]
fn canonical_edges_preserve_orientation_and_ambiguity() {
    let s = b"ACCGTTGACGTTACGTACGTCCGTACGTAGCATGC";
    let a: Vec<_> = canonical(s).map(|(_, w)| w).collect();
    let b: Vec<_> = canonical(&rc(s)).map(|(_, w)| w).collect();
    assert_eq!(a, b.into_iter().rev().collect::<Vec<_>>());
    assert!(canonical(&[b'N'; 64]).next().is_none());
}

#[test]
fn walk_uses_only_observed_edges_and_recovers_both_directions() {
    let mut x = 123456789u64;
    let s: Vec<_> = (0..900)
        .map(|_| {
            x ^= x << 13;
            x ^= x >> 7;
            x ^= x << 17;
            b"ACGT"[(x & 3) as usize]
        })
        .collect();
    let graph = canonical(&s).map(|(_, w)| (w, 100)).collect();
    let v = super::extend(&graph, &s[300..331], 100).unwrap();
    assert_eq!(v, s);
    assert!(canonical(&v).all(|(_, w)| graph.contains_key(&w)));
}
