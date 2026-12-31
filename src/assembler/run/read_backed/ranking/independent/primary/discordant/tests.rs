use super::prefer;

#[test]
fn shared_pairs_do_not_dilute_distinguishing_evidence() {
    let mut masks = vec![3; 200];
    masks.extend(vec![1; 100]);
    masks.extend(vec![2; 160]);
    assert_eq!(prefer(&masks, &[true, true], &[1000, 900], 0), 1);
    assert_eq!(prefer(&masks, &[true, true], &[1000, 800], 0), 0);
    assert_eq!(prefer(&masks, &[true, false], &[1000, 900], 0), 0);
    assert_eq!(prefer(&masks, &[true, true], &[1000, 1100], 0), 0);
}

#[test]
fn no_preference_when_distinguishing_evidence_is_weak() {
    let mut masks = vec![3; 200];
    masks.extend(vec![1; 100]);
    masks.extend(vec![2; 124]);
    assert_eq!(prefer(&masks, &[true, true], &[1000, 990], 0), 0);
    assert_eq!(prefer(&[3; 100], &[true, true], &[1000, 900], 0), 0);
    assert_eq!(prefer(&[2; 100], &[true, true], &[1000, 900], 0), 0);
}

/// `wins` pairs on path 1 only and `losses` on the primary (path 0) only.
fn split(wins: usize, losses: usize) -> Vec<u16> {
    let mut masks = vec![2; wins];
    masks.extend(vec![1; losses]);
    masks
}

#[test]
fn a_five_to_four_margin_is_exactly_enough() {
    // 10 wins to 8 losses is exactly 5:4; 9 to 8 is short of it.
    assert_eq!(prefer(&split(10, 8), &[true, true], &[1000, 900], 0), 1);
    assert_eq!(prefer(&split(9, 8), &[true, true], &[1000, 900], 0), 0);
}

#[test]
fn equal_breadth_does_not_switch_the_primary() {
    // 10 pairs over 800 nt against 8 over 1,000 nt: equal products.
    assert_eq!(prefer(&split(10, 8), &[true, true], &[1000, 800], 0), 0);
    assert_eq!(prefer(&split(10, 8), &[true, true], &[1000, 801], 0), 1);
}
