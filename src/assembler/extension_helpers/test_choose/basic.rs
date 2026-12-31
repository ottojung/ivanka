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
    let (seq, fork) = choose_extension_forked(&mixed, 4, 1, 100, false);
    assert_eq!(seq, b"ACGTA");
    let fork = fork.unwrap();
    assert_eq!((fork.at, fork.base, fork.support), (1, b'T', 8));
    // One minority read is an error, not a haplotype.
    let mut thin = (0..24).map(|_| b"ACGTA".to_vec()).collect::<Vec<_>>();
    thin.push(b"ATGTA".to_vec());
    assert!(choose_extension_forked(&thin, 4, 1, 100, false).1.is_none());
    // A well-covered minority still needs a non-negligible fraction.
    let mut skewed = (0..240).map(|_| b"ACGTA".to_vec()).collect::<Vec<_>>();
    skewed.extend((0..8).map(|_| b"ATGTA".to_vec()));
    assert!(choose_extension_forked(&skewed, 4, 1, 100, false)
        .1
        .is_none());
}

#[test]
fn thin_samples_take_every_column_some_read_reaches() {
    let reads = |v: &[&[u8]]| v.iter().map(|s| s.to_vec()).collect::<Vec<_>>();
    // Two agreeing reads: an ordinary walk stops, a thin sample goes on.
    let agree = reads(&[b"ACGT", b"ACG"]);
    assert!(choose_extension_forked(&agree, 4, 1, 100, false)
        .0
        .is_empty());
    assert_eq!(choose_extension_forked(&agree, 4, 1, 100, true).0, b"ACGT");
    // Five reads split 3:2 at the second base: a thin sample takes the
    // leading base there and stops, so the next round can collect again.
    let split = reads(&[b"ACGT", b"ACGT", b"ACGT", b"AGGT", b"AGGT"]);
    assert_eq!(choose_extension_forked(&split, 4, 1, 100, false).0, b"A");
    assert_eq!(choose_extension_forked(&split, 4, 1, 100, true).0, b"AC");
    // A tie, a lone read against another, and a 2:1 split of three reads
    // are all taken the same way: the leading base (on a tie the first of
    // A, C, G, T), then the round ends. An ordinary walk takes none of them.
    let tie = reads(&[b"ACGT", b"ACGT", b"AGGT", b"AGGT"]);
    assert_eq!(choose_extension_forked(&tie, 4, 1, 100, true).0, b"AC");
    assert_eq!(choose_extension_forked(&tie, 4, 1, 100, false).0, b"A");
    let pair = reads(&[b"ACGT", b"AGGT"]);
    assert_eq!(choose_extension_forked(&pair, 4, 1, 100, true).0, b"AC");
    let few = reads(&[b"ACGT", b"ACGT", b"AGGT"]);
    assert_eq!(choose_extension_forked(&few, 4, 1, 100, true).0, b"AC");
    assert!(choose_extension_forked(&few, 4, 1, 100, false).0.is_empty());
    // The caller-seed 2:1 walk is never called thin (see probe::scan).
}
