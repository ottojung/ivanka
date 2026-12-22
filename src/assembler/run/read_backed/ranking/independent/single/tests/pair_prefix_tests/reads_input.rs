use super::{contig, pair, pair_prefix, reads, Index};

#[test]
fn empty_reads_give_the_empty_summary() {
    let sequence = contig(124, 0);
    let s = pair_prefix::support(&Index::new(&sequence), &reads(Vec::new(), Vec::new()));
    assert_eq!((s.pairs, s.distinct, s.max_multiplicity), (0, 0, 0));
    assert!(s.low_depth() && !s.amplified());
}

#[test]
fn molecule_labels_do_not_change_the_result() {
    let sequence = contig(124, 0);
    let mut seqs = pair(&sequence, 0, 40);
    seqs.extend(pair(&sequence, 10, 50));
    let labelled = pair_prefix::support(&Index::new(&sequence), &reads(seqs.clone(), vec![7, 7]));
    let plain = pair_prefix::support(&Index::new(&sequence), &reads(seqs, Vec::new()));
    assert_eq!(
        (labelled.pairs, labelled.distinct, labelled.max_multiplicity),
        (plain.pairs, plain.distinct, plain.max_multiplicity)
    );
}

#[test]
fn a_trailing_incomplete_record_is_ignored() {
    let sequence = contig(124, 0);
    let mut seqs = pair(&sequence, 0, 40);
    seqs.extend(pair(&sequence, 10, 50));
    seqs.push(b"ACGT".to_vec());
    seqs.push(b"ACGT".to_vec());
    let s = pair_prefix::support(&Index::new(&sequence), &reads(seqs, Vec::new()));
    assert_eq!(s.pairs, 2);
}
