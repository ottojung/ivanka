//! Append the novel-path family, keeping component-attested near-copies.

/// A variant flagged as component-attested has already passed the direct
/// original-pair test that the k-mer near-copy gate only approximates, so it
/// may bypass that gate. With the feature off no flag is ever set and the
/// ordinary family is exactly the whole input list.
pub(crate) fn append_novel(
    contigs: &mut Vec<(String, Vec<u8>)>,
    variants: Vec<(Vec<u8>, bool)>,
    cap: usize,
) {
    #[cfg(feature = "haplotype-cluster-experiment")]
    {
        let (attested, ordinary): (Vec<_>, Vec<_>) =
            variants.into_iter().partition(|(_, attested)| *attested);
        super::haplotype::append(
            contigs,
            ordinary.into_iter().map(|(seq, _)| seq).collect(),
            cap,
        );
        super::near_copy::append_attested(contigs, attested, cap);
    }
    #[cfg(not(feature = "haplotype-cluster-experiment"))]
    super::near_copy::append_attested(contigs, variants, cap);
}
