use super::{contig, pair, pair_prefix, reads, Index};

#[test]
fn report_line_is_fixed() {
    let sequence = contig(124, 0);
    let mut seqs = Vec::new();
    for _ in 0..10 {
        seqs.extend(pair(&sequence, 0, 40));
    }
    let line = pair_prefix::tolerant::line(3, &Index::new(&sequence), &reads(seqs, Vec::new()));
    assert_eq!(
        line,
        "IVANKA_COMPONENT_PAIR_PREFIX_TOLERANT component=3 pairs=10 distinct=1 max=10 \
         dup5=10 amplified=true low_depth=false"
    );
}
