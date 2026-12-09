use super::pure_pair;

#[test]
fn clonal_single_side_is_not_complementary() {
    assert!(!pure_pair(&[1u16; 10], 0, 1));
}

#[test]
fn discordant_halves_are_pure() {
    let mut masks = vec![1u16; 5];
    masks.extend(vec![2; 5]);
    assert!(pure_pair(&masks, 0, 1));
}

#[test]
fn minority_side_is_kept() {
    let mut masks = vec![1u16; 18];
    masks.extend(vec![2; 2]);
    assert!(pure_pair(&masks, 0, 1));
}

#[test]
fn complex_shared_support_is_vetoed() {
    let mut masks = vec![3u16; 50];
    masks.extend(vec![1; 25]);
    masks.extend(vec![2; 25]);
    assert!(!pure_pair(&masks, 0, 1));
}

#[test]
fn one_percent_shared_is_admitted() {
    let mut masks = vec![3u16; 1];
    masks.extend(vec![1; 50]);
    masks.extend(vec![2; 49]);
    assert!(pure_pair(&masks, 0, 1));
}

#[test]
fn above_one_percent_shared_is_vetoed() {
    let mut masks = vec![3u16; 2];
    masks.extend(vec![1; 49]);
    masks.extend(vec![2; 49]);
    assert!(!pure_pair(&masks, 0, 1));
}

#[test]
fn wide_masks_share_the_same_rule() {
    let mut masks = vec![3u64; 1];
    masks.extend(vec![1; 50]);
    masks.extend(vec![2; 49]);
    assert!(pure_pair(&masks, 0, 1));
}
