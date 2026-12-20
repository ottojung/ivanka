// Require distinct pair support for the already emitted sequence, too.
pub(in super::super) fn primary_supported(masks: &[u16], primary: usize) -> bool {
    if masks.is_empty() {
        return false;
    }
    let exact = masks.iter().filter(|&&m| m == 1 << primary).count();
    #[cfg(feature = "umi-independent-assigned-denominator-experiment")]
    let denominator = masks.iter().filter(|&&m| m != 0).count().max(1);
    #[cfg(not(feature = "umi-independent-assigned-denominator-experiment"))]
    let denominator = masks.len();
    exact * 100 >= denominator * 15
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn empty_masks_are_never_supported() {
        assert!(!primary_supported(&[], 0));
    }

    #[cfg(feature = "umi-independent-assigned-denominator-experiment")]
    #[test]
    fn assigned_denominator_makes_a_dense_primary_supported() {
        let mut masks = vec![1u16; 411];
        masks.extend(vec![2u16; 89]);
        masks.extend(vec![0u16; 9656]);
        assert!(primary_supported(&masks, 0));
    }

    #[cfg(not(feature = "umi-independent-assigned-denominator-experiment"))]
    #[test]
    fn all_identities_denominator_keeps_a_dense_primary_unsupported() {
        let mut masks = vec![1u16; 411];
        masks.extend(vec![2u16; 89]);
        masks.extend(vec![0u16; 9656]);
        assert!(!primary_supported(&masks, 0));
    }
}
