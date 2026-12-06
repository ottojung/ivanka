use super::best;

#[test]
fn shared_pairs_do_not_dilute_discriminating_support() {
    let mut masks = vec![3; 70];
    masks.extend(vec![1; 14]);
    masks.extend(vec![2; 6]);
    masks.extend(vec![0; 10]);
    assert_eq!(best(&masks, &[true; 2], &[1000; 2], 0), Some((0, 1)));
}

#[test]
fn insufficient_absolute_or_conditional_support_is_rejected() {
    let mut masks = vec![3; 80];
    masks.extend(vec![1; 15]);
    masks.extend(vec![2; 4]);
    masks.push(0);
    assert_eq!(best(&masks, &[true; 2], &[1000; 2], 0), None);
    let mut masks = vec![3; 10];
    masks.extend(vec![1; 80]);
    masks.extend(vec![2; 10]);
    assert_eq!(best(&masks, &[true; 2], &[1000; 2], 0), None);
}

#[test]
fn rejects_unplaced_majority_and_length_mismatch() {
    let mut masks = vec![3; 10];
    masks.extend(vec![1; 10]);
    masks.extend(vec![2; 10]);
    masks.extend(vec![0; 70]);
    assert_eq!(best(&masks, &[true; 2], &[1000; 2], 0), None);
    let mut masks = vec![3; 70];
    masks.extend(vec![1; 15]);
    masks.extend(vec![2; 15]);
    assert_eq!(best(&masks, &[true; 2], &[1000, 500], 0), None);
}
