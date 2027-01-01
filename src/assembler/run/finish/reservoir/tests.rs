use super::{duplicate, prepare, HashSet};

#[test]
fn containment_is_not_reciprocal() {
    let a: HashSet<_> = (0..100).collect();
    let b: HashSet<_> = (0..150).collect();
    assert!(!duplicate(&a, &b));
    assert!(duplicate(&a, &a));
}

#[test]
fn nonstandard_invocations_do_not_allocate_reservoir() {
    assert!(prepare(false, &[vec![b'A'; 500]], &[50]).is_empty());
}

#[cfg(feature = "haplotype-owner-experiment")]
#[test]
fn residual_contigs_join_after_ranked_originals() {
    use super::extend;
    let dna = |seed: u64| {
        let mut state = seed | 1;
        (0..600)
            .map(|_| {
                state = state
                    .wrapping_mul(6364136223846793005)
                    .wrapping_add(1442695040888963407);
                b"ACGT"[((state >> 33) & 3) as usize]
            })
            .collect::<Vec<_>>()
    };
    let first = dna(1);
    let second = dna(2);
    let pool = extend(vec![first.clone()], &[first.clone(), second.clone()]);
    assert_eq!(pool, vec![first, second]);
}

#[test]
fn duplicates_share_exactly_95_percent_of_each_side() {
    let a: HashSet<u64> = (0..100).collect();
    let b: HashSet<u64> = (5..101).collect(); // 95 in common, 96 words
    assert!(duplicate(&a, &b) && duplicate(&b, &a));
    let c: HashSet<u64> = (6..101).collect(); // 94 in common
    assert!(!duplicate(&a, &c) && !duplicate(&c, &a));
}

#[test]
fn a_reservoir_path_needs_500_letters_and_some_reads() {
    let seq = |n: usize| {
        (0..n)
            .map(|i| b"ACGT"[(i * 7 + i / 13) % 4])
            .collect::<Vec<u8>>()
    };
    assert!(prepare(true, &[seq(499)], &[9]).is_empty());
    assert!(prepare(true, &[seq(900)], &[0]).is_empty());
}
