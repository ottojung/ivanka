use super::merge;

fn pair(first: &[u8], second: &[u8]) -> Vec<Vec<u8>> {
    vec![
        first.to_vec(),
        first.to_vec(),
        second.to_vec(),
        second.to_vec(),
    ]
}

#[test]
fn identical_pairs_merge_umi_groups() {
    let mut seqs = pair(b"AAAA", b"CCCC");
    seqs.extend(pair(b"AAAA", b"CCCC"));
    seqs.extend(pair(b"GGGG", b"TTTT"));
    assert_eq!(merge(&[0, 1, 0], &seqs), [0, 0, 0]);
}

#[test]
fn distinct_pairs_keep_umi_groups() {
    let mut seqs = pair(b"AAAA", b"CCCC");
    seqs.extend(pair(b"GGGG", b"TTTT"));
    assert_eq!(merge(&[0, 1], &seqs), [0, 1]);
}

#[test]
fn shared_pairs_merge_transitively() {
    let mut seqs = pair(b"AAAA", b"CCCC");
    seqs.extend(pair(b"AAAA", b"CCCC"));
    seqs.extend(pair(b"AAAA", b"CCCC"));
    assert_eq!(merge(&[0, 1, 2], &seqs), [0, 0, 0]);
}

#[test]
fn no_pairs_keeps_exact_ids() {
    assert_eq!(merge(&[0, 1, 0], &[]), [0, 1, 0]);
}
