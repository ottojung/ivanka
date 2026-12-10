use super::{anchored_pair, extend_contig, mas3, three_anchor_pairs, truth, Dedup, Params};

/// Distinct pair sequences at one anchor locus (identical anchor mate,
/// other mates starting at 120/121/122) are not independent fragments:
/// MAS3 refuses, while pair-sequence dedup and the original counting
/// (same min-cover 3) accept with exactly one anchor seen.
#[test]
fn distinct_seqs_at_one_anchor_do_not_pass_mas3() {
    let truth = truth(12345, 270);
    let pairs = vec![
        (truth[0..150].to_vec(), truth[120..270].to_vec()),
        (truth[0..150].to_vec(), truth[121..270].to_vec()),
        (truth[0..150].to_vec(), truth[122..270].to_vec()),
    ];
    let (out, record) = extend_contig(&truth[..150], &pairs, &mas3());
    assert_eq!(out, truth[..150]);
    assert_eq!(record.support_anchors, 0);
    for dedup in [Dedup::None, Dedup::Pair] {
        let params = Params {
            dedup,
            min_pairs: 3,
            min_cover: 3,
            ..Params::default()
        };
        let (out, record) = extend_contig(&truth[..150], &pairs, &params);
        assert_eq!(out, truth, "{dedup:?}");
        assert_eq!(record.support_anchors, 1, "{dedup:?}");
    }
}

/// Two distinct anchor loci, however many copies each, do not pass MAS3.
#[test]
fn two_distinct_anchors_do_not_pass_mas3_despite_many_copies() {
    let truth = truth(12345, 270);
    let mut pairs = vec![anchored_pair(&truth, 0, 120); 10];
    pairs.extend(vec![anchored_pair(&truth, 5, 122); 10]);
    let (out, record) = extend_contig(&truth[..150], &pairs, &mas3());
    assert_eq!(out, truth[..150]);
    assert_eq!(record.support_anchors, 0);
}

/// Three distinct anchor loci pass MAS3, however many copies each.
#[test]
fn three_distinct_anchors_pass_mas3_despite_many_copies() {
    let truth = truth(12345, 270);
    let pairs = three_anchor_pairs(&truth, 10);
    let (out, record) = extend_contig(&truth[..150], &pairs, &mas3());
    assert_eq!(out, truth);
    assert_eq!(record.support_anchors, 3);
}
