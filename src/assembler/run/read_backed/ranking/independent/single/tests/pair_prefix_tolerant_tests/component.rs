use super::{contig, pair, pair_prefix, reads, Index};

#[test]
fn component_copies_are_amplified() {
    let sequence = contig(124, 0);
    let mut seqs = Vec::new();
    for _ in 0..10 {
        seqs.extend(pair(&sequence, 0, 40));
    }
    let s = pair_prefix::tolerant::support(&Index::new(&sequence), &reads(seqs, Vec::new()));
    assert_eq!((s.pairs, s.distinct, s.max_multiplicity), (10, 1, 10));
    assert!(s.amplified());
}

#[test]
fn component_error_copy_joins() {
    let sequence = contig(124, 0);
    let mut seqs = Vec::new();
    for _ in 0..5 {
        seqs.extend(pair(&sequence, 0, 40));
    }
    let mut error = pair(&sequence, 0, 40);
    let mate = if error[0] < error[1] { 0 } else { 1 };
    let base = [b'A', b'C', b'G', b'T']
        .into_iter()
        .find(|&base| base != error[mate][1])
        .unwrap();
    error[mate][1] = base;
    seqs.extend(error);
    let s = pair_prefix::tolerant::support(&Index::new(&sequence), &reads(seqs, Vec::new()));
    assert_eq!((s.pairs, s.distinct, s.max_multiplicity), (6, 1, 6));
    assert!(!s.amplified() && s.low_depth());
}
