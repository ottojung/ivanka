use super::{pair, path, rolling_canonical_kmers, run};
use std::collections::HashSet;

#[test]
fn fully_covered_protected_extension_is_consolidated() {
    let (a, b) = (path(0x51, 200), path(0x52, 200));
    let joined = [a.as_slice(), b.as_slice()].concat();
    let reads = pair(&a[50..120]);
    let kept = run(
        vec![joined.clone(), a.clone(), b.clone()],
        vec![150, 100, 100],
        3,
        Some(&reads),
    );
    assert_eq!(kept, vec![joined]);
    let union: HashSet<u64> = kept
        .iter()
        .flat_map(|c| rolling_canonical_kmers(c))
        .collect();
    for seed in [&a, &b] {
        assert!(rolling_canonical_kmers(seed).all(|k| union.contains(&k)));
    }
}

#[test]
fn junction_read_keeps_covered_protected_extension() {
    let (p, q, r, s) = (
        path(0x61, 100),
        path(0x62, 100),
        path(0x63, 100),
        path(0x64, 100),
    );
    let left = [p.as_slice(), q.as_slice(), &r[..50]].concat();
    let right = [&q[50..], r.as_slice(), s.as_slice()].concat();
    let candidate = [q.as_slice(), r.as_slice()].concat();
    let mut read = q[40..].to_vec();
    read.extend(&r[..60]);
    let kept = run(
        vec![left, right, candidate.clone()],
        vec![100, 100, 50],
        3,
        Some(&pair(&read)),
    );
    assert!(kept.iter().any(|c| c == &candidate));
}
