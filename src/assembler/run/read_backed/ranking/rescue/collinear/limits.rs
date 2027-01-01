//! When the collinear rescue looks for a pair of paths at all.
use std::collections::HashSet;

/// At least half of the pairs are placed, and some lie on the primary (bit 0).
pub(super) fn worth_pairing(masks: &[u16], placed: usize) -> bool {
    let total = masks.len();
    !(placed * 2 < total || total == 0 || !masks.iter().any(|m| m & 1 != 0))
}

/// Together the two paths hold 95% of the base path's words.
pub(super) fn covers_base(base: &HashSet<u64>, a: &HashSet<u64>, b: &HashSet<u64>) -> bool {
    !base.is_empty()
        && base
            .iter()
            .filter(|k| a.contains(k) || b.contains(k))
            .count()
            * 100
            >= base.len() * 95
}

#[cfg(test)]
mod tests {
    use super::{covers_base, worth_pairing, HashSet};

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

    #[test]
    fn two_paths_holding_95_percent_of_the_base_words_cover_it() {
        let base: HashSet<u64> = (0..100).collect();
        let (a, b): (HashSet<u64>, HashSet<u64>) = ((0..50).collect(), (50..95).collect());
        assert!(covers_base(&base, &a, &b));
        assert!(!covers_base(&base, &a, &(50..94).collect()));
        assert!(!covers_base(&HashSet::new(), &a, &b));
    }
}
