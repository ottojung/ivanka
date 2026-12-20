use super::primary_supported;

#[test]
fn empty_masks_are_never_supported() {
    assert!(!primary_supported(&[], 0));
}

#[cfg(not(feature = "umi-independent-assigned-denominator-experiment"))]
#[test]
fn all_identities_denominator_keeps_a_dense_primary_unsupported() {
    let mut masks = vec![1u16; 411];
    masks.extend(vec![2u16; 89]);
    masks.extend(vec![0u16; 9656]);
    assert!(!primary_supported(&masks, 0));
}

#[cfg(feature = "umi-independent-assigned-denominator-experiment")]
#[test]
fn assigned_denominator_makes_a_dense_primary_supported() {
    let mut masks = vec![1u16; 411];
    masks.extend(vec![2u16; 89]);
    masks.extend(vec![0u16; 9656]);
    assert!(primary_supported(&masks, 0));
}

#[cfg(feature = "umi-independent-assigned-denominator-experiment")]
#[test]
fn assigned_denominator_keeps_the_fifteen_percent_boundary() {
    let mut masks = vec![1u16; 150];
    masks.extend(vec![2u16; 850]);
    assert!(primary_supported(&masks, 0));
    let mut masks = vec![1u16; 149];
    masks.extend(vec![2u16; 851]);
    assert!(!primary_supported(&masks, 0));
}
