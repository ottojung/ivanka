use super::choose;

#[test]
fn thin_detour_yields_to_contained_candidate() {
    // Primary 0 (2000 nt) holds candidate 1 (1000 nt) plus a thin detour.
    let lengths = [2000, 1000];
    let mut masks = vec![3; 80];
    masks.extend(vec![1; 30]);
    assert_eq!(choose(&masks, &[true; 2], &lengths, 0), 1);
    assert_eq!(choose(&masks, &[true, false], &lengths, 0), 0);
    masks.extend(vec![1; 20]);
    assert_eq!(choose(&masks, &[true; 2], &lengths, 0), 0);
}

#[test]
fn candidate_must_lie_inside_primary() {
    let lengths = [2000, 1000];
    let mut masks = vec![3; 80];
    masks.extend(vec![2; 5]);
    assert_eq!(choose(&masks, &[true; 2], &lengths, 0), 0);
    assert_eq!(choose(&[], &[true; 2], &lengths, 0), 0);
}
