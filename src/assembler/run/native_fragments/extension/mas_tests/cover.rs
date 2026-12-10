use super::{pair, reads, run, truth};
use std::collections::HashSet;

/// C4: the +1bp borderline extension admitted at exactly three anchors is
/// refused at a four-anchor floor, matching the sealed cover3/cover4 split.
#[test]
fn three_anchor_borderline_refused_at_four() {
    let truth = truth(12345, 270);
    let contig = truth[..150].to_vec();
    let candidate = truth[..151].to_vec();
    let mut seqs = Vec::new();
    for start in [100, 110, 120] {
        seqs.extend(pair(&truth[..150], &truth[start..151]));
    }
    let reads = reads(seqs);
    let candidates = vec![(candidate.clone(), 3)];
    assert_eq!(
        run(&contig, &candidates, &reads, true),
        vec![candidate.clone()]
    );
    let contigs = vec![contig.clone()];
    let mut represented = HashSet::new();
    super::super::represent::cover(&mut represented, &contig);
    let four = super::super::evidence::Mas { min_anchors: 4 };
    assert!(super::super::evidence::eligible(&contigs, &candidates, &reads, Some(four)).is_empty());
    assert!(!contigs.is_empty());
}
