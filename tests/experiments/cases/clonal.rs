use super::{extend_contig, mas3, truth, Dedup, Params};

/// C4 (unit reproduction): the original counting reproduces the full
/// extension from copies of one fragment, with exactly one anchor locus.
#[test]
fn clonal_copies_extend_by_default_with_one_anchor() {
    let truth = truth(12345, 270);
    let pair = (truth[..150].to_vec(), truth[120..270].to_vec());
    let pairs = vec![pair; 8];
    let (out, record) = extend_contig(&truth[..150], &pairs, &Params::default());
    assert_eq!(out, truth);
    assert_eq!(record.support, 8);
    assert_eq!(record.support_seqs, 1);
    assert_eq!(record.support_anchors, 1);
}

/// C1 (clonal rejection): MAS3 adds nothing from copies of one molecule,
/// however many PCR copies are present.
#[test]
fn clonal_copies_add_zero_under_mas3() {
    let truth = truth(12345, 270);
    let pair = (truth[..150].to_vec(), truth[120..270].to_vec());
    let pairs = vec![pair; 8];
    let (out, record) = extend_contig(&truth[..150], &pairs, &mas3());
    assert_eq!(out, truth[..150]);
    assert_eq!(record.right_added + record.left_added, 0);
    assert_eq!(record.support_anchors, 0);
}

/// Exact-duplicate collapse also refuses one amplified fragment, but
/// (unlike anchor dedup) it still counts error variants as independent.
#[test]
fn pair_dedup_refuses_one_amplified_fragment() {
    let truth = truth(12345, 270);
    let pair = (truth[..150].to_vec(), truth[120..270].to_vec());
    let params = Params {
        dedup: Dedup::Pair,
        ..Params::default()
    };
    let (out, _) = extend_contig(&truth[..150], &vec![pair; 4], &params);
    assert_eq!(out, truth[..150]);
}
