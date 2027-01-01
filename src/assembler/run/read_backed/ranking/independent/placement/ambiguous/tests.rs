use super::Index;
#[test]
fn ambiguous_exact_pair_requires_both_complete_inward_mates() {
    let mut sequence = vec![b'A'; 80];
    sequence.extend(vec![b'C'; 80]);
    let index = Index::new(&sequence);
    let left = vec![b'A'; 40];
    let right = vec![b'C'; 40];
    assert!(index.any_inward(&left, &right));
    assert!(!index.inward(&left, &right));
    assert!(!index.any_inward(&right, &left));
    let mut wrong = right.clone();
    wrong[39] = b'G';
    assert!(!index.any_inward(&left, &wrong));
    // A mate whose first word is nowhere in the sequence is not placed.
    assert!(!index.any_inward(&[b'G'; 40], &right));
}
