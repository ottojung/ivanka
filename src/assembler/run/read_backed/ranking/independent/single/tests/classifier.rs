use super::{
    classify, contig,
    counts::{membership_counts, single_counts},
    pair, reads, Index,
};

/// The diagnostic may add a log line, never a different classification.
/// In the default configuration this is the feature-off no-op check.
#[test]
fn classification_counts_are_unchanged_by_the_diagnostic() {
    let sequence = contig(124, 0);
    let other = contig(124, 1);
    let mut seqs = pair(&sequence, 0, 40);
    seqs.extend(pair(&sequence, 10, 50));
    let reads = reads(seqs, vec![7, 8]);
    let (a, b) = (Index::new(&sequence), Index::new(&other));
    for (total, placed) in [(10usize, 7usize), (10, 3)] {
        let expected = if placed * 3 >= total * 2 {
            single_counts(&a, &b, &reads)
        } else {
            membership_counts(&a, &b, &reads)
        };
        assert_eq!(
            classify(&sequence, &other, &reads, total, placed, placed, 2),
            expected
        );
    }
}

#[cfg(feature = "umi-independent-assigned-denominator-experiment")]
#[test]
fn feature_on_classifier_reports_the_molecule_support_line() {
    use super::molecule_support;
    let sequence = contig(124, 0);
    let mut seqs = pair(&sequence, 0, 40);
    seqs.extend(pair(&sequence, 10, 50));
    let reads = reads(seqs, vec![7, 7]);
    assert_eq!(
        molecule_support(3, &Index::new(&sequence), &reads),
        "IVANKA_COMPONENT_MOLECULE_SUPPORT component=3 molecules=1 identities=2 max_identities=2"
    );
}
