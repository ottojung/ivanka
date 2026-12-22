use super::*;

#[test]
fn represented_requires_an_accepted_contig() {
    let contigs = vec![b"ACGT".repeat(10)];
    let inside = rolling_canonical_kmers(&contigs[0]).next().unwrap();
    assert!(represented(&contigs, inside) && !represented(&contigs, u64::MAX));
}

#[test]
fn defer_keeps_the_best_seed_per_contig() {
    let mut walked = Walked::default();
    walked.add(&b"ACGT".repeat(200), 0);
    let first = rolling_canonical_kmers(&b"ACGT".repeat(200))
        .next()
        .unwrap();
    let mut pending = vec![None];
    walked.defer(first, 10, &mut pending);
    walked.defer(first, 12, &mut pending);
    walked.defer(first, 11, &mut pending);
    assert_eq!(pending, vec![Some((first, 12))]);
}

#[test]
fn distinct_length_rejects_only_the_truncation_band() {
    assert!(distinct_length(9632, 9650));
    assert!(distinct_length(9632, 9616));
    assert!(distinct_length(1000, 950));
    assert!(distinct_length(1000, 899));
    assert!(!distinct_length(18550, 17430));
    assert!(!distinct_length(1000, 900));
    assert!(!distinct_length(1000, 949));
}

#[test]
fn near_copy_requires_most_kmers() {
    let mut walked = Walked::default();
    let contig = b"ACGT".repeat(200);
    walked.add(&contig, 0);
    assert!(walked.near_copy(&contig));
    assert!(walked.near_copy(b"ACGT"));
    assert!(!walked.near_copy(&b"TTTT".repeat(200)));
}
