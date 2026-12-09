use super::*;
#[test]
fn extension_consensus() {
    let a = (0..16).map(|_| b"ACGTA".to_vec()).collect::<Vec<_>>();
    assert_eq!(choose_extension(&a, 10, 4, 100), b"ACGTA");
    let mut b = a;
    b.extend((0..8).map(|_| b"ATGTA".to_vec()));
    assert_eq!(choose_extension(&b, 10, 4, 100), b"A");
}

#[test]
fn fork_needs_coverage_and_fraction() {
    let mut mixed = (0..16).map(|_| b"ACGTA".to_vec()).collect::<Vec<_>>();
    mixed.extend((0..8).map(|_| b"ATGTA".to_vec()));
    let (seq, fork) = choose_extension_forked(&mixed, 4, 1, 100);
    assert_eq!(seq, b"ACGTA");
    let fork = fork.unwrap();
    assert_eq!((fork.at, fork.base, fork.support), (1, b'T', 8));
    // One minority read is an error, not a haplotype.
    let mut thin = (0..24).map(|_| b"ACGTA".to_vec()).collect::<Vec<_>>();
    thin.push(b"ATGTA".to_vec());
    assert!(choose_extension_forked(&thin, 4, 1, 100).1.is_none());
    // A well-covered minority still needs a non-negligible fraction.
    let mut skewed = (0..240).map(|_| b"ACGTA".to_vec()).collect::<Vec<_>>();
    skewed.extend((0..8).map(|_| b"ATGTA".to_vec()));
    assert!(choose_extension_forked(&skewed, 4, 1, 100).1.is_none());
}
