//! When the collinear rescue looks for a pair of paths at all.

/// At least half of the pairs are placed, and some lie on the primary (bit 0).
pub(super) fn worth_pairing(masks: &[u16], placed: usize) -> bool {
    let total = masks.len();
    !(placed * 2 < total || total == 0 || !masks.iter().any(|m| m & 1 != 0))
}

#[cfg(test)]
mod tests {
    use super::worth_pairing;

    #[test]
    fn half_placed_with_primary_pairs_is_enough() {
        // Every pair on the primary: still worth pairing.
        assert!(worth_pairing(&[0b011, 0b101], 2));
        // Two of four placed is exactly half; one is not.
        assert!(worth_pairing(&[1, 0b10, 0, 0], 2));
        assert!(!worth_pairing(&[1, 0, 0, 0], 1));
        // No pair on the primary, or no pairs at all.
        assert!(!worth_pairing(&[0b10, 0b100], 2));
        assert!(!worth_pairing(&[], 0));
    }
}
