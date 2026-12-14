use super::{pair, path, run};

#[test]
fn lower_support_container_does_not_consolidate() {
    let (a, b) = (path(0x53, 200), path(0x54, 100));
    let joined = [a.as_slice(), b.as_slice()].concat();
    let kept = run(
        vec![joined, b.clone()],
        vec![10, 100],
        2,
        Some(&pair(&b[20..80])),
    );
    assert_eq!(kept.len(), 2);
}

#[test]
fn short_seed_is_never_consolidated() {
    let long = path(0x91, 200);
    let short = long[..20].to_vec();
    let kept = run(
        vec![long.clone(), short],
        vec![100, 100],
        2,
        Some(&pair(&long[50..120])),
    );
    assert_eq!(kept.len(), 2);
}
