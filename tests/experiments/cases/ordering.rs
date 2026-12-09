use super::{extend_contig, mas3, three_anchor_pairs, truth, Params};

/// Many copies of one exact pair extend by the original counting with
/// one anchor, and add nothing under MAS3.
#[test]
fn many_copies_at_one_anchor_do_not_pass_mas3() {
    let truth = truth(12345, 270);
    let pair = (truth[..150].to_vec(), truth[120..270].to_vec());
    let (out, record) = extend_contig(&truth[..150], &vec![pair.clone(); 8], &Params::default());
    assert_eq!(out, truth);
    assert_eq!(record.support, 8);
    assert_eq!(record.support_anchors, 1);
    let (out, _) = extend_contig(&truth[..150], &vec![pair; 8], &mas3());
    assert_eq!(out, truth[..150]);
}

/// A non-qualifying record at locus 0 (anchor mate present, other mate
/// unrelated) must not consume that locus: the three qualifying anchor
/// loci behind it still pass MAS3.
#[test]
fn nonqualifying_record_does_not_consume_an_anchor_locus() {
    let genome = truth(12345, 270);
    let other = truth(777, 270);
    let mut pairs = vec![(genome[0..150].to_vec(), other[0..150].to_vec())];
    pairs.extend(three_anchor_pairs(&genome, 1));
    let (out, record) = extend_contig(&genome[..150], &pairs, &mas3());
    assert_eq!(out, genome);
    assert_eq!(record.support_anchors, 3);
}
