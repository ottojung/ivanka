use super::best;

#[test]
fn shared_primary_can_be_replaced_by_better_cover() {
    // The primary is a mosaic: all its fragments are explained by the
    // other two candidates, but it omits many discriminative fragments.
    let mut masks = vec![0b011; 25];
    masks.extend(vec![0b101; 25]);
    masks.extend(vec![0b010; 20]);
    masks.extend(vec![0b100; 20]);
    masks.extend(vec![0; 10]);
    assert_eq!(best(&masks, &[true; 3], &[1000; 3], 0), Some((1, 2)));
}

#[test]
fn reject_small_unique_support_or_lost_primary() {
    let mut masks = vec![0b011; 70];
    masks.extend(vec![0b101; 20]);
    masks.extend(vec![0b100; 10]);
    assert!(best(&masks, &[true; 3], &[1000; 3], 0).is_none());
    let mut masks = vec![0b011; 45];
    masks.extend(vec![0b100; 45]);
    masks.extend(vec![0b001; 10]);
    assert!(best(&masks, &[true; 3], &[2000, 1000, 1000], 0).is_none());
}

#[test]
fn reject_noncomparable_length_and_ineligible_paths() {
    let mut masks = vec![0b011; 25];
    masks.extend(vec![0b101; 25]);
    masks.extend(vec![0b010; 25]);
    masks.extend(vec![0b100; 25]);
    assert!(best(&masks, &[true, true, false], &[1000; 3], 0).is_none());
    assert!(best(&masks, &[true; 3], &[2000, 500, 1000], 0).is_none());
}
