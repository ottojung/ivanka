use super::prune;

pub(super) fn e(s: &str) -> (String, Vec<u8>) {
    (">x".to_string(), s.as_bytes().to_vec())
}

pub(super) fn seqs(v: &[(String, Vec<u8>)]) -> Vec<String> {
    v.iter()
        .map(|x| String::from_utf8(x.1.clone()).unwrap())
        .collect()
}

#[test]
fn removes_exact_containment_and_duplicate() {
    let out = prune(&[e("AAACCCGGGTTT"), e("CCCGGG"), e("AAACCCGGGTTT")]);
    assert_eq!(seqs(&out), vec!["AAACCCGGGTTT"]);
}

#[test]
fn removes_reverse_complement_containment() {
    let child = "AAAACCCCGGGG";
    let parent = "AAAACCCCGGGCCCCGGGGTTTT";
    let out = prune(&[e(parent), e(child)]);
    assert_eq!(seqs(&out), vec![parent]);
}

#[test]
fn single_and_empty_are_unchanged() {
    assert_eq!(prune(&[]).len(), 0);
    assert_eq!(prune(&[e("ACGT")]).len(), 1);
}
