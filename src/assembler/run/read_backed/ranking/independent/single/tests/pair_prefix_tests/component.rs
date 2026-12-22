use super::{contig, pair, pair_prefix, reads, Index};

#[test]
fn copies_of_one_fragment_are_amplified() {
    let sequence = contig(124, 0);
    let mut seqs = Vec::new();
    for _ in 0..10 {
        seqs.extend(pair(&sequence, 0, 40));
    }
    let s = pair_prefix::support(&Index::new(&sequence), &reads(seqs, Vec::new()));
    assert_eq!((s.pairs, s.distinct, s.max_multiplicity), (10, 1, 10));
    assert!(s.amplified());
}

#[test]
fn independent_fragments_stay_distinct() {
    let sequence = contig(124, 0);
    let mut seqs = pair(&sequence, 0, 40);
    seqs.extend(pair(&sequence, 10, 50));
    let s = pair_prefix::support(&Index::new(&sequence), &reads(seqs, Vec::new()));
    assert_eq!((s.pairs, s.max_multiplicity), (2, 1));
    assert!(!s.amplified());
}

#[test]
fn pairs_outside_the_component_are_ignored() {
    let sequence = contig(124, 0);
    let unrelated = contig(124, 1);
    let s = pair_prefix::support(
        &Index::new(&sequence),
        &reads(pair(&unrelated, 0, 40), Vec::new()),
    );
    assert_eq!((s.pairs, s.distinct, s.max_multiplicity), (0, 0, 0));
}
