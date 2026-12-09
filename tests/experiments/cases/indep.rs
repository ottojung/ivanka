use super::{extend_contig, mas3, truth, Params};

fn distinct_pairs(truth: &[u8]) -> Vec<(Vec<u8>, Vec<u8>)> {
    vec![
        (truth[..150].to_vec(), truth[120..270].to_vec()),
        (truth[5..150].to_vec(), truth[122..270].to_vec()),
        (truth[10..150].to_vec(), truth[125..270].to_vec()),
    ]
}

/// C2 (independent acceptance): MAS3 accepts the same extension when
/// three genuinely distinct fragments (distinct anchor loci) support it,
/// and the result contains the full clonal child sequence.
#[test]
fn independent_fragments_extend_under_mas3() {
    let truth = truth(12345, 270);
    let clonal = (truth[..150].to_vec(), truth[120..270].to_vec());
    let (clonal_child, _) = extend_contig(&truth[..150], &vec![clonal; 8], &Params::default());
    let (out, record) = extend_contig(&truth[..150], &distinct_pairs(&truth), &mas3());
    assert_eq!(out, truth);
    assert!(record.support_anchors >= 3);
    assert!(out.windows(clonal_child.len()).any(|w| w == clonal_child));
}
