use super::{contig, molecule, pair, reads, Index};

#[test]
fn support_counts_one_molecule_once_and_deduplicates_identities() {
    let sequence = contig(124, 0);
    let mut seqs = pair(&sequence, 0, 40);
    seqs.extend(pair(&sequence, 10, 50));
    // The third pair repeats the first identity under another molecule.
    seqs.extend(pair(&sequence, 0, 40));
    let s = molecule::support(&Index::new(&sequence), &reads(seqs, vec![7, 7, 8]));
    assert_eq!((s.molecules, s.identities, s.max_identities), (1, 2, 2));
}

#[test]
fn support_skips_pairs_without_a_molecule_label() {
    let sequence = contig(124, 0);
    let mut seqs = pair(&sequence, 0, 40);
    seqs.extend(pair(&sequence, 10, 50));
    let s = molecule::support(&Index::new(&sequence), &reads(seqs, vec![7]));
    assert_eq!((s.molecules, s.identities, s.max_identities), (1, 1, 1));
}

#[test]
fn support_ignores_pairs_outside_the_component() {
    let sequence = contig(124, 0);
    let unrelated = contig(124, 1);
    let s = molecule::support(
        &Index::new(&sequence),
        &reads(pair(&unrelated, 0, 40), vec![7]),
    );
    assert_eq!((s.molecules, s.identities, s.max_identities), (0, 0, 0));
}

#[test]
fn support_is_empty_without_reads() {
    let sequence = contig(124, 0);
    let s = molecule::support(&Index::new(&sequence), &reads(Vec::new(), Vec::new()));
    assert_eq!((s.molecules, s.identities, s.max_identities), (0, 0, 0));
}
