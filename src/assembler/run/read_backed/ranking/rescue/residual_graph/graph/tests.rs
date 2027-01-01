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

#[test]
fn a_walk_round_a_cycle_stops_where_it_started() {
    let mut x = 987654321u64;
    let mut unit: Vec<_> = (0..300)
        .map(|_| {
            x ^= x << 13;
            x ^= x >> 7;
            x ^= x << 17;
            b"ACGT"[(x & 3) as usize]
        })
        .collect();
    unit[299] = b'C';
    let cycle = unit.repeat(3);
    let graph = canonical(&cycle).map(|(_, w)| (w, 100)).collect();
    let v = super::extend(&graph, &cycle[0..31], 100).unwrap();
    // Each direction stops before it repeats a 31-letter word: 629 letters.
    assert_eq!(v.len(), 629);
}
