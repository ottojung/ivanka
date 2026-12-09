use super::{pair, reads, run, truth};

/// C1: fifteen distinct left-mate lengths all join the same candidate while
/// the right mate keeps one extending locus. Record counting extends; anchor
/// counting refuses because the locus is one, not fifteen.
#[test]
fn one_anchor_is_rejected_under_mas() {
    let truth = truth(12345, 270);
    let candidate = truth[..270].to_vec();
    let mut seqs = Vec::new();
    for len in 130..=144 {
        seqs.extend(pair(&truth[..len], &truth[100..270]));
    }
    let reads = reads(seqs);
    let candidates = vec![(candidate.clone(), 15)];
    assert_eq!(
        run(&truth[..150], &candidates, &reads, false),
        vec![candidate]
    );
    assert_eq!(
        run(&truth[..150], &candidates, &reads, true),
        vec![truth[..150].to_vec()]
    );
}
