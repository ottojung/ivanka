use super::{pair, reads, run, truth};

/// C2: three original pairs extend the same candidate from three distinct
/// extender loci; MAS3 accepts at the sealed minimum of three.
#[test]
fn three_anchors_extend_under_mas() {
    let truth = truth(12345, 270);
    let candidate = truth[..270].to_vec();
    let mut seqs = Vec::new();
    for start in [100, 110, 120] {
        seqs.extend(pair(&truth[..150], &truth[start..270]));
    }
    let reads = reads(seqs);
    let candidates = vec![(candidate.clone(), 3)];
    assert_eq!(
        run(&truth[..150], &candidates, &reads, true),
        vec![candidate]
    );
}
