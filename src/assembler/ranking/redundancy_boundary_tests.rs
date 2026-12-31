use super::{overlap, rolling_canonical_kmers, tests::dna, HashSet};

#[test]
fn union_shadow_switches_only_at_the_canonical_repeat_boundary() {
    let a = dna(871, 2500);
    let b = dna(493, 2500);
    let retained = vec![a.clone(), b.clone()];
    for (length, repeated) in [(293, false), (294, true)] {
        let seq = [a.as_slice(), b.as_slice(), &a[..length]].concat();
        let kmers = rolling_canonical_kmers(&seq).collect::<Vec<_>>();
        let unique = kmers.iter().collect::<HashSet<_>>().len();
        assert_eq!(kmers.len() - unique, length - 30);
        assert_eq!((kmers.len() - unique) * 100 >= kmers.len() * 5, repeated);
        let (valid, shared, short_shadow, _) = overlap(&seq, &retained);
        assert!(!short_shadow);
        assert_eq!(shared * 20 >= valid * 19, repeated);
    }
}

#[test]
fn short_fragment_shadow_requires_one_contig_unless_substantially_repeated() {
    let a = dna(871, 1600);
    let b = dna(493, 1600);
    let long = [a.as_slice(), &dna(1631, 4800)].concat();
    let retained = vec![long, b.clone()];
    let joined = [a.as_slice(), b.as_slice()].concat();
    let repeated = [a.as_slice(), b.as_slice(), a.as_slice()].concat();
    let (valid, shared, short, _) = overlap(&joined, &retained);
    assert!(shared * 20 < valid * 17);
    assert!(!short);
    let (valid, shared, short, _) = overlap(&repeated, &retained);
    assert!(shared * 20 >= valid * 19);
    assert!(short);
    let (valid, shared, short, _) = overlap(&a, &retained);
    assert_eq!(valid, shared);
    assert!(short);
}

#[test]
fn no_valid_windows_do_not_imply_shared_windows() {
    assert_eq!(overlap(b"NNNN", &[]), (0, 0, false, false));
}

#[test]
fn exactly_five_percent_repeated_words_count_the_union() {
    // 2 x 2,508 nt and a 294-nt repeat of the first: 264 of 5,280 words (5%) repeat.
    let (a, b) = (dna(871, 2508), dna(493, 2508));
    let seq = [a.as_slice(), b.as_slice(), &a[..294]].concat();
    let (valid, shared, _, _) = overlap(&seq, &[a, b]);
    // Every word but the 60 across the two joins lies in a or b.
    assert_eq!((valid, shared), (5280, 5220));
}
